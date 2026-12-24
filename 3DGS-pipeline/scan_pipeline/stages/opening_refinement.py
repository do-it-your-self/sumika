"""フェーズ 6: 一部しか測れていない窓とドアを、写真から切り抜いて測り直す。"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import pycolmap
from pydantic import NonNegativeInt, PositiveInt

from scan_pipeline.decision_points.mask_review import MASK_REVIEW, MaskToReview, MaskVerdict
from scan_pipeline.decision_points.opening_validity import NAMES
from scan_pipeline.decisions.point import Judge
from scan_pipeline.stages.object_labels import read_points
from scan_pipeline.stages.objects_to_keep import LABELS, SCENE_PHOTOS
from scan_pipeline.stages.photo_set import PHOTO_SET
from scan_pipeline.stages.scene_values import JUDGEMENTS, OPENINGS, SOURCES
from scan_pipeline.stages.splat_training import CHECK_GPU
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.images.close_up import Cut, cut_wide, show_mask
from scan_processing.labels.box_segmentation import Box, Pointing, segment_boxes
from scan_processing.labels.files import read_labels
from scan_processing.scene.photo_measure import View, look_through
from scan_processing.scene.remeasure import Outline, Remeasured, remeasure
from scan_processing.scene.scene_part import (
    Fact,
    Opening,
    ScenePart,
    Source,
    describe_length,
    read_part,
    round_mm,
    write_part,
)

REFINEMENTS = "out/scene/refinements.json"
MASK_PHOTOS = "mask_photos"
"""写真の切り取りと、切り抜きを重ねた画像。"""
PHOTO_PX = 1000
"""切り取った写真の、長い辺。"""
ABOVE_GROUND = "opening.height_above_outside_ground_m"


class RefineParams(StageParams):
    photos: PositiveInt = 2
    """窓やドア 1 つにつき、よく写っている順に何枚の写真から測るか。"""
    retries: NonNegativeInt = 3
    """切り抜きに全体が入っていないとき、何回まで切り抜き直すか。"""


@dataclass(frozen=True)
class Shot:
    """窓やドア 1 つの写っている写真 1 枚。"""

    opening: Opening
    photo: str
    name: str
    """MASK_PHOTOS の中での名前。"""
    cut: Cut
    pointing: Pointing


@dataclass(frozen=True)
class Shape:
    """写真 1 枚に写った、窓やドアの形。"""

    shot: Shot
    mask: np.ndarray
    box: Box | None = None
    """mask に全体が入らなかったときの、全体を囲む枠。"""


def _find_partial(version: Path) -> list[Opening]:
    """本物の窓やドアのうち、全体を測れたとは言えないもの。"""
    judged = {
        (fact.subject, fact.key): fact.value for fact in read_part(version / JUDGEMENTS).facts
    }
    return [
        opening
        for opening in read_part(version / OPENINGS).entities
        if judged[opening.ref, "opening.confirmed"] == "opening"
        and judged[opening.ref, "opening.measured_whole"] != "whole"
    ]


def _looks_at_masks(work: StageWork[RefineParams]) -> bool:
    """規則では、切り抜きに全体が入っているか分からないので、測り直さない。"""
    if work.desk.judge_of(MASK_REVIEW) is Judge.RULE:
        return False
    return bool(_find_partial(work.folders.version))


def _refine_openings(work: StageWork[RefineParams]) -> str:
    version = work.folders.version
    partial = _find_partial(version)
    (version / MASK_PHOTOS).mkdir()
    if not _looks_at_masks(work):
        write_part(version / REFINEMENTS, ScenePart())
        if not partial:
            return "一部しか測れていない窓とドアはありません"
        return (
            f"一部しか測れていない窓とドアが {len(partial)} か所あります。写真から測り直すには、"
            f"{MASK_REVIEW.name} の判断を {Judge.CLAUDE} か {Judge.HUMAN} に任せてください"
        )
    shapes = _segment(work, _take_shots(work, partial))
    facts = _measure(work, partial, shapes)
    write_part(version / REFINEMENTS, ScenePart(facts=facts))
    measured = sum(fact.key == "opening.width_m" for fact in facts)
    return (
        f"一部しか測れていない窓とドア {len(partial)} か所のうち、{measured} か所を"
        "写真から測り直しました"
    )


def _take_shots(work: StageWork[RefineParams], partial: Sequence[Opening]) -> list[Shot]:
    version = work.folders.version
    ranked = {each.object: each.photos for each in read_part(version / SCENE_PHOTOS).object_photos}
    shots = []
    for opening in partial:
        number = _number_of(opening)
        for photo in ranked[number][: work.params.photos]:
            name = f"{number}-{photo.rank}"
            taken = work.folders.cameras / PHOTO_SET / IMAGES / photo.photo
            cut = cut_wide(taken, photo.box_px, _find_cut(version, name), PHOTO_PX)
            shots.append(Shot(opening, photo.photo, name, cut, Pointing(cut.place(photo.box_px))))
    return shots


def _number_of(opening: Opening) -> int:
    return int(opening.object.removeprefix("object:"))


def _find_cut(version: Path, name: str) -> Path:
    return version / MASK_PHOTOS / f"{name}.jpg"


def _segment(work: StageWork[RefineParams], shots: Sequence[Shot]) -> list[Shape]:
    """全体が入るまで切り抜き直す。どうしても入らなければ、答えてもらった枠を使う。"""
    version = work.folders.version
    shapes, pending = [], shots
    for attempts_left in range(work.params.retries, -1, -1):
        if not pending:
            break
        masks = segment_boxes(
            work.tools.segmentation_python,
            work.tools.sam3_weights,
            [(_find_cut(version, shot.name), shot.pointing) for shot in pending],
        )
        reviewed = _review(work, [*zip(pending, masks, strict=True)], attempts_left)
        pending = []
        for shot, mask, verdict in reviewed:
            if verdict.whole:
                shapes.append(Shape(shot, mask))
            elif attempts_left == 0:
                shapes.append(Shape(shot, mask, verdict.box))
            else:
                pointing = Pointing(verdict.box, verdict.include, verdict.exclude)
                pending.append(replace(shot, pointing=pointing))
    return shapes


def _review(
    work: StageWork[RefineParams], masks: Sequence[tuple[Shot, np.ndarray]], attempts_left: int
) -> list[tuple[Shot, np.ndarray, MaskVerdict]]:
    """切り抜きごとの答え。答えを使えなかったものは除く。"""
    version = work.folders.version
    attempt = work.params.retries + 1 - attempts_left
    materials = {}
    for shot, mask in masks:
        picture = f"{MASK_PHOTOS}/{shot.name}-{attempt}.jpg"
        show_mask(_find_cut(version, shot.name), mask, shot.pointing.box, version / picture)
        materials[f"{shot.opening.ref}/{shot.photo}/{attempt}"] = MaskToReview(
            kind=shot.opening.kind,
            photo=shot.photo,
            picture=picture,
            width=shot.cut.width,
            height=shot.cut.height,
            **asdict(shot.pointing),
            found=bool(mask.any()),
            folder=version,
        )
    decided = work.desk.decide_each(MASK_REVIEW, materials)
    # AI の答えを使えないと規則で決まるが、規則では、全体が入っているか分からない
    return [
        (shot, mask, each.answer)
        for (shot, mask), each in zip(masks, decided.values(), strict=True)
        if each.judge is not Judge.RULE
    ]


def _measure(
    work: StageWork[RefineParams], partial: Sequence[Opening], shapes: Sequence[Shape]
) -> list[Fact]:
    version = work.folders.version
    splats = read_labels(version / LABELS)
    points = read_points(version)
    before = {(fact.subject, fact.key): fact for fact in read_part(version / OPENINGS).facts}
    # 写真は model の中にあるので、測り終えるまで持っておく
    model = pycolmap.Reconstruction(work.folders.cameras / PHOTO_SET / MODEL)
    source = SOURCES[work.desk.judge_of(MASK_REVIEW)]
    facts = []
    for opening in partial:
        used = [shape for shape in shapes if shape.shot.opening == opening]
        if not used:
            continue
        floor_m = None
        if (opening.ref, "opening.sill_height_m") in before:
            floor_m = _find_base(opening, "opening.sill_height_m", before)
        found = remeasure(
            opening.kind,
            [Outline(_look(model, shape.shot), shape.mask, shape.box) for shape in used],
            points,
            points[splats.objects == _number_of(opening)],
            floor_m,
        )
        if found is not None:
            photos = [used[number].shot.photo for number in found.photos]
            facts += _describe(opening, found, before, source, photos)
    return facts


def _look(model: pycolmap.Reconstruction, shot: Shot) -> View:
    image = model.find_image_with_name(shot.photo)
    return View(image, look_through(shot.cut, model.camera(image.camera_id)))


def _find_base(opening: Opening, key: str, before: Mapping[tuple[str, str], Fact]) -> float:
    """床や地面の高さ。前に測った下端の高さから、床や地面からの高さを引く。"""
    return before[opening.ref, "opening.bottom_y_m"].value - before[opening.ref, key].value


def _describe(
    opening: Opening,
    found: Remeasured,
    before: Mapping[tuple[str, str], Fact],
    source: Source,
    photos: Sequence[str],
) -> list[Fact]:
    extent = found.extent
    evidence = [{"type": "photo", "name": name} for name in photos]
    method = {
        "tool": "refine_openings",
        "detail": f"写真 {len(photos)} 枚の{NAMES[opening.kind]}の切り抜きを、壁の面に当てて測った",
    }
    others = {"source": source, "evidence": evidence}
    if not found.is_usual:
        size = f"幅 {extent.width_m:.2f} m、高さ {extent.height_m:.2f} m"
        method["detail"] += f"が、{size}になり、面か切り抜きを間違えたとみられる"
        return [_tell_whole(opening, "unsure", method, others)]
    whole, uncertainty = "whole", {"plus_minus": round_mm(found.softness_m)}
    if found.is_cut_off:
        method["detail"] += "。写真の端で切れているので、実際はこれより大きい"
        whole, uncertainty = "part", {**uncertainty, "lower_bound": True}
    lengths = {
        "opening.width_m": extent.width_m,
        "opening.height_m": extent.height_m,
        "opening.bottom_y_m": extent.bottom_m,
        "opening.top_y_m": extent.top_m,
    }
    for key, edge_m, base in (
        ("opening.sill_height_m", extent.bottom_m, "opening.sill_height_m"),
        ("opening.head_height_m", extent.top_m, "opening.sill_height_m"),
        (ABOVE_GROUND, extent.bottom_m, ABOVE_GROUND),
    ):
        if (opening.ref, base) in before:
            lengths[key] = edge_m - _find_base(opening, base, before)
    facts = []
    for key, value in lengths.items():
        told = dict(method)
        level = before[opening.ref, key].method.get("level")
        if level is not None:
            told["level"] = level
        fact = describe_length(opening.ref, key, value, told, **others)
        facts.append(fact.model_copy(update={"uncertainty": uncertainty}))
    return [*facts, _tell_whole(opening, whole, method, others)]


def _tell_whole(
    opening: Opening, value: str, method: dict[str, Any], others: dict[str, Any]
) -> Fact:
    return Fact(
        subject=opening.ref, key="opening.measured_whole", value=value, method=method, **others
    )


STAGES = (
    Stage(
        name="refine_openings",
        title="窓とドアの測り直し",
        folder="version",
        outputs=(MASK_PHOTOS, REFINEMENTS),
        run=_refine_openings,
        params_type=RefineParams,
        tools=("segmentation_python", "sam3_weights"),
        decisions=(MASK_REVIEW,),
        if_program_fails=CHECK_GPU,
        uses_gpu=_looks_at_masks,
    ),
)
