"""フェーズ 2: 間違った場所に置かれた区間を直す。

歩いた道筋が正しい場所にあると分かっているときは、どの工程も何もしない。そのときも、流し終えた
ことが分かるように、空のフォルダーかファイルを置く。
"""

from collections.abc import Collection, Mapping, Sequence
from itertools import product
from pathlib import Path
from shutil import copyfile

import numpy as np
import pycolmap
from pydantic import NonNegativeInt, PositiveFloat, PositiveInt

from scan_pipeline.decision_points.alignment_acceptance import is_walk_in_place, list_places
from scan_pipeline.decision_points.repair_reference_photos import (
    REPAIR_REFERENCE_PHOTOS,
    UncheckedStretch,
    UncheckedWalk,
)
from scan_pipeline.decision_points.repair_sections import (
    REPAIR_SECTIONS,
    MoveChoice,
    UnplacedSection,
    UnplacedSections,
)
from scan_pipeline.decision_points.stray_photos import STRAY_PHOTOS, StrayRun, StrayRuns
from scan_pipeline.stages.camera_positions import (
    ALIGNED,
    CHECK,
    CHECK_GPU,
    DATABASE,
    MODEL,
    SolveParams,
    compares_on_gpu,
    read_device,
)
from scan_pipeline.stages.photo_selection import CHOSEN, PHOTOS
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.cameras.alignment import (
    AlignmentCheck,
    Stretch,
    count_landmarks,
    find_transform,
    measure_alignment,
    register_landmarks,
)
from scan_processing.cameras.colmap import leave_out, write_list
from scan_processing.cameras.reference import ReferenceScan, choose_landmarks, load_reference
from scan_processing.cameras.repair import move_photos, solve_again
from scan_processing.cameras.sections import Fit, Section, Walk, find_walk
from scan_processing.cameras.strays import Stray, find_strays
from scan_processing.video.selection import read_frame_table

MORE_LANDMARKS = "more_landmarks"
"""目印を足した結果。DATABASE と MODEL を入れる。"""
REPAIRED = "repaired"
"""区間を動かして、計算し直した結果。MODEL と CHECK を入れる。"""
LEFT_OUT = "left_out.txt"
"""学習に使わない写真の名前。"""
NOTHING_TO_REPAIR = "直すところはありません"
# 確かめられていない所の前後も、この秒数だけ見比べる
MARGIN_S = 3.0


class RegisterParams(StageParams):
    reference_every: PositiveInt = 2
    """基準の写真の何枚ごとに 1 枚を、目印に足すか。"""
    margin: NonNegativeInt = 250
    """同じ場所を写していると分かっている基準の写真の、前後何枚までと見比べるか。"""
    max_pairs: PositiveInt = 800_000
    """見比べる写真の組の上限。"""


class MoveParams(SolveParams):
    drop_below: NonNegativeInt = 100
    """動かし方の決まらない区間は、写真がこれより少なければ捨ててよい。"""


class TrimParams(StageParams):
    isolated_times: PositiveFloat = 3
    """前後の写真との間が、ふだんの間隔の何倍より空いていれば、道筋から切り離されていると見なすか。

    決まった数のフレームの中から 1 枚ずつ選ぶので、間の写真が外れていなくても、2 倍までは空く。
    """
    max_photos: PositiveInt = 10
    """外れた写真がこれより長く続くときは、道筋の一部と見なす。"""


def find_positions(cameras: Path) -> Path:
    """CHECK と MODEL の入ったフォルダー。直したものがあれば、直したほうを返す。"""
    if (cameras / REPAIRED / MODEL).exists():
        return cameras / REPAIRED
    return cameras / ALIGNED


def read_check(positions: Path) -> AlignmentCheck:
    return AlignmentCheck.model_validate_json((positions / CHECK).read_text(encoding="utf-8"))


def _read_times(work: StageWork) -> dict[str, float]:
    frames = read_frame_table(work.folders.frames / CHOSEN)
    return {frame.photo_name: frame.time_s for frame in frames}


def _registers_on_gpu(work: StageWork) -> bool:
    if is_walk_in_place(read_check(work.folders.cameras / ALIGNED)):
        return False
    return compares_on_gpu(work)


def _add_landmarks(work: StageWork[RegisterParams]) -> str:
    aligned = work.folders.cameras / ALIGNED
    more = work.folders.cameras / MORE_LANDMARKS
    more.mkdir()
    check = read_check(aligned)
    if is_walk_in_place(check):
        return NOTHING_TO_REPAIR
    reference = load_reference(work.inputs.reference)
    times = _read_times(work)
    walk = find_walk(pycolmap.Reconstruction(aligned / MODEL), times, reference)
    unchecked = walk.unchecked(check.close_m)
    stretches = [_photos_around(sections, times) for sections in unchecked]
    material = UncheckedWalk(
        stretches=[
            UncheckedStretch(
                start_s=sections[0].start_s,
                end_s=sections[-1].end_s,
                photos=len(photos),
                seen_in=_find_seen_in(walk, sections, reference),
            )
            for sections, photos in zip(unchecked, stretches, strict=True)
        ],
        reference_photos=len(reference.poses),
        reference_every=work.params.reference_every,
        margin=work.params.margin,
        max_pairs=work.params.max_pairs,
    )
    names = list(reference.poses)
    pairs = set()
    for search in work.desk.decide(REPAIR_REFERENCE_PHOTOS, material).searches:
        inside = names[search.first : search.last + 1]
        landmarks = choose_landmarks(reference, inside, search.reference_every)
        pairs.update(product(landmarks, stretches[search.stretch][:: search.photo_every]))

    copyfile(aligned / DATABASE, more / DATABASE)
    model = register_landmarks(
        work.tools.colmap,
        more / DATABASE,
        aligned / MODEL,
        reference,
        sorted(pairs),
        more / MODEL,
        read_device(work.folders.cameras),
    )
    found = [image.name for image in model.images.values() if image.name in reference.poses]
    return (
        f"確かめられていない {len(stretches)} か所を、基準の写真と {len(pairs)} 組見比べ、"
        f"位置の求まった目印が {len(walk.landmarks)} 枚から {len(found)} 枚になりました"
    )


def _photos_around(sections: Sequence[Section], times: Mapping[str, float]) -> list[str]:
    start, end = sections[0].start_s - MARGIN_S, sections[-1].end_s + MARGIN_S
    return [name for name, time_s in times.items() if start <= time_s <= end]


def _find_seen_in(walk: Walk, sections: Sequence[Section], reference: ReferenceScan) -> list[int]:
    numbers = {section.number for section in sections}
    seen = {landmark.name for landmark in walk.landmarks if landmark.section in numbers}
    return [index for index, name in enumerate(reference.poses) if name in seen]


def _move_sections(work: StageWork[MoveParams]) -> str:
    more = work.folders.cameras / MORE_LANDMARKS
    repaired = work.folders.cameras / REPAIRED
    repaired.mkdir()
    if not (more / MODEL).exists():
        return NOTHING_TO_REPAIR
    close_m = read_check(work.folders.cameras / ALIGNED).close_m
    reference = load_reference(work.inputs.reference)
    times = _read_times(work)
    model = pycolmap.Reconstruction(more / MODEL)
    walk = find_walk(model, times, reference)
    fits, dropped = _decide_moves(work, walk, close_m)
    moves = {
        name: fit.transform for number, fit in fits.items() for name in walk.sections[number].photos
    }
    move_photos(model, moves)
    kept = times.keys() - {name for number in dropped for name in walk.sections[number].photos}
    # 目印も外す。動画の写真の位置を合わせ直したあとで、足し直す
    leave_out(model, [i for i in model.reg_image_ids() if model.image(i).name not in kept])
    to_solve = model.num_reg_images()
    placed = solve_again(
        work.tools.colmap,
        more / DATABASE,
        work.folders.frames / PHOTOS,
        model,
        times,
        repaired / MODEL,
        min_points=work.params.min_points,
        max_jump=work.params.max_jump,
    )
    placed.transform(find_transform(placed, reference, close_m))
    placed.write(repaired / MODEL)
    check = measure_alignment(
        placed,
        reference,
        times,
        landmarks_tried=count_landmarks(more / DATABASE, reference),
        close_m=close_m,
    )
    (repaired / CHECK).write_text(check.model_dump_json(indent=2), encoding="utf-8")
    return (
        f"{_describe_moves(walk, fits, dropped)}計算し直しても当てにならない "
        f"{to_solve - check.photos_placed} 枚を外し、動画の写真 {check.photos_placed} 枚の位置が"
        f"求まりました。目印 {check.landmarks} 枚のうち {check.close} 枚が {close_m} m 以内に"
        "重なりました"
    )


def _describe_moves(walk: Walk, fits: Collection[int], dropped: Collection[int]) -> str:
    unsure = [s.number for s in walk.sections if s.number not in {*fits, *dropped}]
    text = f"{len(walk.sections)} 個の区間のうち {len(fits)} 個を目印に合わせて動かしました。"
    if dropped:
        text += f"捨てたのは、{_list_sections(walk, dropped)}です。"
    if unsure:
        text += f"確かめられないまま残したのは、{_list_sections(walk, unsure)}です。"
    return text


def _list_sections(walk: Walk, numbers: Collection[int]) -> str:
    sections = [walk.sections[number] for number in numbers]
    return list_places(
        [Stretch(start_s=s.start_s, end_s=s.end_s, photos=len(s.photos)) for s in sections]
    )


def _decide_moves(
    work: StageWork[MoveParams], walk: Walk, close_m: float
) -> tuple[dict[int, Fit], list[int]]:
    """区間の番号ごとの動かし方と、捨てる区間の番号を返す。"""
    fits = {section.number: section.fit for section in walk.sections if section.fit is not None}
    candidates = {
        section.number: walk.fits_for(section) for section in walk.sections if section.fit is None
    }
    if not candidates:
        return fits, []
    unplaced = UnplacedSections(
        sections=[
            _describe_section(walk, walk.sections[number], choices)
            for number, choices in candidates.items()
        ],
        close_m=close_m,
        drop_below=work.params.drop_below,
    )
    dropped = []
    for placement in work.desk.decide(REPAIR_SECTIONS, unplaced).placements:
        if placement.action == "drop":
            dropped.append(placement.section)
        if placement.action == "move":
            [fits[placement.section]] = [
                fit
                for fit in candidates[placement.section]
                if list(fit.sections) == placement.fit_of
            ]
    return fits, dropped


def _describe_section(walk: Walk, section: Section, fits: Sequence[Fit]) -> UnplacedSection:
    landmarks = [landmark for landmark in walk.landmarks if landmark.section == section.number]
    return UnplacedSection(
        section=section.number,
        start_s=section.start_s,
        end_s=section.end_s,
        photos=len(section.photos),
        choices=[
            MoveChoice(
                fit_of=list(fit.sections),
                landmarks=fit.landmarks,
                close=fit.close,
                turn_deg=round(fit.turn_deg, 1),
                scale=round(fit.scale, 3),
                misses_m=[round(fit.miss(landmark), 3) for landmark in landmarks],
            )
            for fit in fits
        ],
    )


def _leave_out_strays(work: StageWork[TrimParams]) -> str:
    cameras = work.folders.cameras
    if not (cameras / REPAIRED / MODEL).exists():
        write_list(cameras / LEFT_OUT, [])
        return NOTHING_TO_REPAIR
    times = _read_times(work)
    model = pycolmap.Reconstruction(cameras / REPAIRED / MODEL)
    centers = {
        image.name: image.projection_center()
        for image in model.images.values()
        if image.name in times
    }
    usual_s = np.median(np.diff(sorted(times.values())))
    isolated_s = round(work.params.isolated_times * float(usual_s), 2)
    strays = find_strays(centers, times, isolated_s)
    if not strays:
        write_list(cameras / LEFT_OUT, [])
        return "道筋から外れた写真はありません"
    poses = load_reference(work.inputs.reference).poses.values()
    known = np.array([pose.tgt_origin_in_src() for pose in poses])
    runs = StrayRuns(
        runs=[_describe_stray(stray, centers, times, known) for stray in strays],
        isolated_s=isolated_s,
        max_photos=work.params.max_photos,
    )
    chosen = sorted(set(work.desk.decide(STRAY_PHOTOS, runs).leave_out))
    names = [name for number in chosen for name in strays[number].photos]
    write_list(cameras / LEFT_OUT, names)
    return (
        f"道筋から外れた写真 {len(strays)} か所のうち {len(chosen)} か所、{len(names)} 枚を"
        "学習に使わないことにしました"
    )


def _describe_stray(
    stray: Stray,
    centers: Mapping[str, np.ndarray],
    times: Mapping[str, float],
    known: np.ndarray,
) -> StrayRun:
    first, last = stray.photos[0], stray.photos[-1]
    from_reference = [np.linalg.norm(known - centers[name], axis=1).min() for name in stray.photos]
    return StrayRun(
        photos=len(stray.photos),
        start_s=times[first],
        end_s=times[last],
        away_m=round(stray.away_m, 2),
        gap_before_s=round(times[first] - times[stray.before], 2),
        step_before_m=round(float(np.linalg.norm(centers[first] - centers[stray.before])), 2),
        gap_after_s=round(times[stray.after] - times[last], 2),
        step_after_m=round(float(np.linalg.norm(centers[stray.after] - centers[last])), 2),
        from_reference_m=round(float(np.median(from_reference)), 2),
    )


STAGES = (
    Stage(
        name="repair_register",
        title="直す：写真を足す",
        folder="cameras",
        outputs=(MORE_LANDMARKS,),
        run=_add_landmarks,
        params_type=RegisterParams,
        tools=("colmap",),
        inputs=("reference",),
        decisions=(REPAIR_REFERENCE_PHOTOS,),
        if_program_fails=CHECK_GPU,
        uses_gpu=_registers_on_gpu,
    ),
    Stage(
        name="repair_move",
        title="直す：区間を動かす",
        folder="cameras",
        outputs=(REPAIRED,),
        run=_move_sections,
        params_type=MoveParams,
        tools=("colmap",),
        inputs=("reference",),
        decisions=(REPAIR_SECTIONS,),
    ),
    Stage(
        name="repair_trim",
        title="直す：外れた写真を除く",
        folder="cameras",
        outputs=(LEFT_OUT,),
        run=_leave_out_strays,
        params_type=TrimParams,
        inputs=("reference",),
        decisions=(STRAY_PHOTOS,),
    ),
)
