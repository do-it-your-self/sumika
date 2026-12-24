"""フェーズ 6: 床の高さと、窓とドアの寸法を測り、本物の窓やドアかを決める。"""

from collections.abc import Collection, Iterable
from typing import Any, Literal

import numpy as np
import pycolmap

from scan_pipeline.decision_points.opening_validity import (
    NAMES,
    OPENING_VALIDITY,
    OpeningToJudge,
)
from scan_pipeline.decision_points.thumbnail_choice import (
    THUMBNAIL_CHOICE,
    PhotosToChoose,
    PhotoToChoose,
)
from scan_pipeline.decisions.desk import Decided
from scan_pipeline.decisions.point import Answer, Judge
from scan_pipeline.stages.object_labels import read_points
from scan_pipeline.stages.objects_to_keep import LABELS, SCENE_PHOTOS
from scan_pipeline.stages.photo_set import PHOTO_SET
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.cameras.reference import load_reference
from scan_processing.images.close_up import cut_out
from scan_processing.labels.files import LabeledSplats, SplatObject, read_labels
from scan_processing.scene.levels import (
    INDOOR_NAMES,
    MIN_PLANE_SPLATS,
    OUTDOOR_NAMES,
    Level,
    Surroundings,
    find_level_under,
    find_levels,
    find_steps,
    fit_plane,
    look_around,
)
from scan_processing.scene.openings import (
    MIN_SIZE_M,
    OpeningBox,
    find_ground_below,
    find_neighbours,
    measure_box,
)
from scan_processing.scene.scene_part import (
    SCAN,
    Entity,
    Fact,
    Opening,
    Relation,
    ScenePart,
    Source,
    describe_length,
    read_part,
    round_mm,
    write_part,
)

LEVELS = "out/scene/levels.json"
OPENINGS = "out/scene/openings.json"
JUDGEMENTS = "out/scene/judgements.json"
CLOSE_UPS = "opening_photos"
"""窓とドアの判断で見せる、写真の切り取り。"""
CLOSE_UP_PX = 1000
"""切り取った写真の、長い辺。"""
OPENING_NAMES: tuple[Literal["window", "door"], ...] = ("window", "door")
"""窓とドアとして測る物の名前。"""
MIN_SPREAD_M = 0.01
NEIGHBOURS = 5
"""近くの物を、窓やドア 1 つにつき何個まで書くか。"""


def _find_named(splats: LabeledSplats, names: Collection[str]) -> np.ndarray:
    """粒ごとに、names のどれかの名前が付いているか。"""
    ids = [label.id for label in splats.table.labels if label.name in names]
    return np.isin(splats.labels, ids)


def _measure_levels(work: StageWork[StageParams]) -> str:
    version = work.folders.version
    splats = read_labels(version / LABELS)
    points = read_points(version)
    model = pycolmap.Reconstruction(work.folders.cameras / PHOTO_SET / MODEL)
    steps = find_steps(
        [*load_reference(work.inputs.reference).poses.values()],
        np.array([point.xyz for point in model.points3D.values()]),
    )
    levels = find_levels(steps)
    outdoor = _find_named(splats, OUTDOOR_NAMES)
    indoor = _find_named(splats, INDOOR_NAMES)

    entities, facts = [Entity(type="scan", ref=SCAN)], _describe_coordinates()
    kinds = []
    for number, level in enumerate(levels, 1):
        entities.append(Entity(type="level", ref=f"level:{number}"))
        around = look_around(level, points, outdoor, indoor)
        facts += _describe_level(f"level:{number}", level, around)
        kinds.append(_tell_kind(around))
    relations, offsets = _put_on_levels(splats.table.objects, levels)
    write_part(
        version / LEVELS, ScenePart(entities=entities, relations=relations, facts=facts + offsets)
    )
    if not levels:
        return "同じ高さを歩いた所が短く、床の段が見つかりませんでした"
    found = "、".join(
        f"{name} {level.height_m:.2f} m"
        for name, level in zip(map(KIND_NAMES.get, kinds), levels, strict=True)
    )
    return f"床の段が {len(levels)} つ見つかりました（{found}）"


KIND_NAMES = {
    "outdoor_ground": "外の地面",
    "indoor_floor": "家の中の床",
    None: "外か家の中か分からない段",
}


def _describe_coordinates() -> list[Fact]:
    method = {"tool": "levels", "detail": "基準のスキャンの、メートルの座標に合わせてある"}
    return [
        describe_length(SCAN, "frame.meters_per_unit", 1.0, method),
        Fact(subject=SCAN, key="frame.up", value=[0.0, 1.0, 0.0], method=method),
    ]


def _tell_kind(around: Surroundings) -> str | None:
    share = around.outdoor_share()
    if share is None:
        return None
    if share > 0.5:
        return "outdoor_ground"
    return "indoor_floor"


def _describe_level(ref: str, level: Level, around: Surroundings) -> list[Fact]:
    count = len(around.outdoor) + len(around.indoor)
    facts = [
        describe_length(
            ref,
            "level.height_m",
            level.height_m,
            _tell("levels", f"歩いた所の足元 {len(level.steps)} か所の高さの中央値"),
            plus_minus_m=max(level.spread_m, MIN_SPREAD_M),
        )
    ]
    kind, share = _tell_kind(around), around.outdoor_share()
    if share is not None:
        facts.append(
            Fact(
                subject=ref,
                key="level.kind",
                value=kind,
                method=_tell(
                    "levels", f"まわりの床と地面の粒 {count} 個のうち、{share:.0%} が地面か芝生"
                ),
                uncertainty={"confidence": round(abs(share - 0.5) * 2, 2)},
            )
        )
    if kind == "outdoor_ground" and len(around.outdoor) >= MIN_PLANE_SPLATS:
        plane = fit_plane(around.outdoor)
        facts.append(
            Fact(
                subject=ref,
                key="level.ground_plane",
                value={"normal": round_mm(plane.normal), "point": round_mm(plane.point)},
                method=_tell("levels", f"地面と芝生の粒 {len(around.outdoor)} 個に合わせた面"),
                uncertainty={"median_residual_m": round_mm(plane.residual_m)},
            )
        )
    return facts


def _put_on_levels(
    objects: list[SplatObject], levels: list[Level]
) -> tuple[list[Relation], list[Fact]]:
    relations, facts = [], []
    for each in objects:
        bottom = each.box.min[1]
        order = find_level_under(levels, bottom)
        if order is None:
            continue
        ref = f"rel:on_level:{each.id}"
        relations.append(
            Relation(
                ref=ref,
                kind="on_level",
                subject=f"object:{each.id}",
                target=f"level:{order + 1}",
            )
        )
        facts.append(
            describe_length(
                ref,
                "relation.vertical_offset_m",
                bottom - levels[order].height_m,
                _tell("levels", "床の段から、物の下端（粒の低いほうから 2 %）までの高さ"),
            )
        )
    return relations, facts


def _tell(tool: str, detail: str, **others: Any) -> dict[str, Any]:
    return {"tool": tool, "detail": detail, **others}


def _measure_openings(work: StageWork[StageParams]) -> str:
    version = work.folders.version
    splats = read_labels(version / LABELS)
    points = read_points(version)
    outdoor = points[_find_named(splats, OUTDOOR_NAMES)]
    kinds = {label.id: label.name for label in splats.table.labels if label.name in OPENING_NAMES}
    floors = _read_floors(read_part(version / LEVELS))
    order = np.argsort(splats.objects, kind="stable")
    ends = np.cumsum(np.bincount(splats.objects))
    points_of = {
        each.id: points[order[ends[each.id - 1] : ends[each.id]]] for each in splats.table.objects
    }

    part = ScenePart()
    doubtful = 0
    for each in splats.table.objects:
        if each.label not in kinds:
            continue
        opening = Opening(
            ref=f"opening:{each.id}", object=f"object:{each.id}", kind=kinds[each.label]
        )
        part.entities.append(opening)
        box = measure_box(points_of[each.id])
        method = _tell("openings", f"粒 {each.splats} 個の、幅・高さ・奥行きの 2〜98 % の範囲")
        status = None
        if box.is_scrap():
            status = "candidate"
            method["detail"] += (
                f"。幅か高さが {MIN_SIZE_M} m に満たず、間違って名前の付いた切れ端とみられる"
            )
            doubtful += 1
        part.facts.extend(_describe_box(opening.ref, box, method, status))
        part.facts.extend(_describe_heights(opening, box, floors, outdoor, method, status))
        others = {number: other for number, other in points_of.items() if number != each.id}
        relations, facts = _describe_neighbours(each.id, box, points_of[each.id], others)
        part.relations.extend(relations)
        part.facts.extend(facts)
    write_part(version / OPENINGS, part)
    summary = f"窓とドア {len(part.entities)} か所の寸法を測りました"
    if doubtful:
        summary += f"（{doubtful} か所は小さすぎるので、寸法を採用しません）"
    return summary


def _read_floors(levels: ScenePart) -> dict[str, tuple[str, float]]:
    """物の ref ごとの、載っている段の ref と高さ。"""
    heights = {fact.subject: fact.value for fact in levels.facts if fact.key == "level.height_m"}
    return {
        relation.subject: (relation.target, heights[relation.target])
        for relation in levels.relations
    }


def _describe_box(
    ref: str, box: OpeningBox, method: dict[str, Any], status: Literal["candidate"] | None
) -> list[Fact]:
    _, edge_soft, _ = box.softness_m
    width_soft, height_soft, _ = box.size_softness_m
    lengths = (
        ("opening.width_m", box.size_m[0], width_soft),
        ("opening.height_m", box.size_m[1], height_soft),
        ("opening.bottom_y_m", box.low[1], edge_soft),
        ("opening.top_y_m", box.high[1], edge_soft),
    )
    across = _tell(
        "openings", f"{method['detail']}。面に垂直な水平の向きで、どちらが外かは分からない"
    )
    return [
        Fact(
            subject=ref,
            key="object.box",
            value={
                "center": round_mm(box.center),
                "axes": round_mm(box.axes),
                "size": round_mm(box.size_m),
            },
            method=method,
            uncertainty={"plus_minus": round_mm(box.size_softness_m)},
            status=status,
        ),
        *(
            describe_length(ref, key, value, method, plus_minus_m=soft, status=status)
            for key, value, soft in lengths
        ),
        Fact(
            subject=ref,
            key="opening.normal",
            value=round_mm(box.axes[2]),
            method=across,
            status=status,
        ),
    ]


def _describe_heights(
    opening: Opening,
    box: OpeningBox,
    floors: dict[str, tuple[str, float]],
    outdoor: np.ndarray,
    method: dict[str, Any],
    status: Literal["candidate"] | None,
) -> list[Fact]:
    """床からの高さと、外の地面からの高さ。"""
    soft = box.softness_m[1]
    facts = []
    if opening.object in floors:
        level, floor = floors[opening.object]
        facts += [
            describe_length(
                opening.ref,
                key,
                edge - floor,
                {**method, "level": level},
                plus_minus_m=soft,
                status=status,
            )
            for key, edge in (
                ("opening.sill_height_m", box.low[1]),
                ("opening.head_height_m", box.high[1]),
            )
        ]
    ground = find_ground_below(box, outdoor)
    if ground is not None:
        detail = f"{method['detail']}。地面は、近くの地面と芝生の粒の高さの中央値"
        facts.append(
            describe_length(
                opening.ref,
                "opening.height_above_outside_ground_m",
                box.low[1] - ground.height_m,
                _tell("openings", detail),
                plus_minus_m=soft + ground.spread_m,
                status=status,
            )
        )
    return facts


def _describe_neighbours(
    number: int,
    box: OpeningBox,
    points: np.ndarray,
    others: dict[int, np.ndarray],
) -> tuple[list[Relation], list[Fact]]:
    """近い物のいくつかと、真下にある物の全部。"""
    neighbours = find_neighbours(box, points, others)
    method = _tell("openings", "一番近い粒どうしの距離と、物の上端から窓やドアの下端までの高さ")
    relations, facts = [], []

    def relate(kind: Literal["near", "below"], other: int, values: dict[str, float]) -> None:
        ref = f"rel:{kind}:{number}:{other}"
        relations.append(
            Relation(ref=ref, kind=kind, subject=f"opening:{number}", target=f"object:{other}")
        )
        facts.extend(describe_length(ref, key, value, method) for key, value in values.items())

    for each in neighbours[:NEIGHBOURS]:
        relate(
            "near",
            each.number,
            {
                "relation.distance_m": each.distance_m,
                "relation.horizontal_distance_m": each.apart_m,
                "relation.vertical_offset_m": each.drop_m,
            },
        )
    for each in neighbours:
        if each.is_below:
            relate(
                "below",
                each.number,
                {
                    "relation.horizontal_distance_m": each.apart_m,
                    "relation.vertical_offset_m": each.drop_m,
                },
            )
    return relations, facts


def _judge_openings(work: StageWork[StageParams]) -> str:
    version = work.folders.version
    measured = read_part(version / OPENINGS)
    values = {(fact.subject, fact.key): fact.value for fact in measured.facts}
    ranked = {each.object: each.photos for each in read_part(version / SCENE_PHOTOS).object_photos}
    taken = work.folders.cameras / PHOTO_SET / IMAGES
    (version / CLOSE_UPS).mkdir()

    openings, candidates = {}, {}
    for opening in measured.entities:
        number = int(opening.object.removeprefix("object:"))
        photos = []
        for photo in ranked[number]:
            picture = f"{CLOSE_UPS}/{number}-{photo.rank}.jpg"
            cut_out(taken / photo.photo, photo.box_px, version / picture, CLOSE_UP_PX)
            photos.append(
                PhotoToChoose(
                    photo=photo.photo,
                    visible_splats=photo.visible_splats,
                    agreeing_splats=photo.agreeing_splats,
                    in_frame=photo.in_frame,
                    picture=picture,
                )
            )
        best = {"photo": None, "picture": None}
        if photos:
            best = {"photo": photos[0].photo, "picture": photos[0].picture}
        openings[opening.ref] = OpeningToJudge(
            kind=opening.kind,
            width_m=values[opening.ref, "opening.width_m"],
            height_m=values[opening.ref, "opening.height_m"],
            depth_m=values[opening.ref, "object.box"]["size"][2],
            sill_height_m=values.get((opening.ref, "opening.sill_height_m")),
            above_ground_m=values.get((opening.ref, "opening.height_above_outside_ground_m")),
            folder=version,
            **best,
        )
        if len(photos) > 1:
            candidates[opening.object] = PhotosToChoose(
                label=NAMES[opening.kind], photos=photos, folder=version
            )

    verdicts = work.desk.decide_each(OPENING_VALIDITY, openings)
    choices = work.desk.decide_each(THUMBNAIL_CHOICE, candidates)
    facts = []
    for ref, decided in verdicts.items():
        seen = [name for name in (openings[ref].photo,) if name is not None]
        facts += [
            _describe_answer(ref, "opening.confirmed", decided.answer.verdict, decided, seen),
            _describe_answer(ref, "opening.measured_whole", decided.answer.coverage, decided, seen),
        ]
    for ref, decided in choices.items():
        seen = [each.photo for each in candidates[ref].photos]
        facts.append(
            _describe_answer(ref, "object.thumbnail_photo", decided.answer.photo, decided, seen)
        )
    write_part(version / JUDGEMENTS, ScenePart(facts=facts))
    real = [each.answer for each in verdicts.values() if each.answer.verdict == "opening"]
    partial = sum(answer.coverage == "part" for answer in real)
    return (
        f"窓とドア {len(verdicts)} か所のうち、本物は {len(real)} か所です"
        f"（{partial} か所は、一部しか測れていません）"
    )


SOURCES = {Judge.RULE: Source.MEASURED, Judge.CLAUDE: Source.AI, Judge.HUMAN: Source.PERSON}


def _describe_answer(
    ref: str, key: str, value: str, decided: Decided[Answer], photos: Iterable[str]
) -> Fact:
    return Fact(
        subject=ref,
        key=key,
        value=value,
        source=SOURCES[decided.judge],
        method=_tell("judge_scene", decided.answer.reason),
        evidence=[{"type": "photo", "name": name} for name in photos] or None,
    )


STAGES = (
    Stage(
        name="levels",
        title="床の高さの検出",
        folder="version",
        outputs=(LEVELS,),
        run=_measure_levels,
        params_type=StageParams,
        inputs=("reference",),
    ),
    Stage(
        name="openings",
        title="窓とドアの計測",
        folder="version",
        outputs=(OPENINGS,),
        run=_measure_openings,
        params_type=StageParams,
    ),
    Stage(
        name="judge_scene",
        title="窓とドアとサムネイルの判定",
        folder="version",
        outputs=(CLOSE_UPS, JUDGEMENTS),
        run=_judge_openings,
        params_type=StageParams,
        decisions=(OPENING_VALIDITY, THUMBNAIL_CHOICE),
    ),
)
