"""人に、ブラウザーのページで答えてもらう。"""

import json
import shutil
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from scan_pipeline.answer_pages.land_page import make_land_page
from scan_pipeline.answer_pages.object_page import make_object_page
from scan_pipeline.answer_pages.page import Page
from scan_pipeline.answer_pages.server import PageServer
from scan_pipeline.decision_points.land_range import LAND_RANGE
from scan_pipeline.decision_points.object_review import OBJECT_REVIEW
from scan_pipeline.decisions.desk import MATERIAL, find_fault, mark_material
from scan_pipeline.decisions.saved_answers import REVIEW, read_answer, save_answer
from scan_pipeline.errors import PipelineError, describe_invalid
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow.progress import StageProgress, check_stages
from scan_pipeline.workflow.run_lock import hold_folders
from scan_pipeline.workflow.stage import Stage

FILES = Path(__file__).parent / "files"
PAGES: Mapping[str, Callable[[ScanSettings, Path], Page]] = {
    LAND_RANGE.name: make_land_page,
    OBJECT_REVIEW.name: make_object_page,
}
REASON = "ページで選びました"


def ask_person(stages: Sequence[Stage], settings: ScanSettings, name: str, port: int) -> str:
    """name の判断の答えを、ページで受け取って保存する。次にすることを返す。"""
    [(number, point)] = [
        (number, point)
        for number, stage in enumerate(stages)
        for point in stage.decisions
        if point.name == name
    ]
    folders = settings.folders
    saved = read_answer(folders.version, name)
    if settings.answers.get(name) != saved:
        raise PipelineError(
            f"設定のファイルに [answers.{name}] があります。ページで答えるときは、消してください"
        )
    folder = folders.version / REVIEW / name
    with hold_folders([folders.cameras, folders.version]):
        progress = _require_finished(check_stages(stages[: number + 1], settings))
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        page = PAGES[name](settings, folder)
    mark = mark_material(page.material)
    answer = page.first_answer
    if saved is not None and saved.get(MATERIAL) == mark:
        answer = saved
    shutil.copy(FILES / f"{name}.html", folder / "index.html")
    for shared in ("page.css", "answer.js"):
        shutil.copy(FILES / shared, folder)
    values = {**page.shown, MATERIAL: mark, "answer": answer}
    (folder / "page.json").write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")

    def take_answer(sent: dict[str, Any]) -> str | None:
        try:
            given = point.answer_type.model_validate({"reason": REASON, **sent})
        except ValidationError as error:
            return describe_invalid(error)
        fault = find_fault(point, page.material, given)
        if fault is None:
            save_answer(folders.version, name, {MATERIAL: mark, **given.model_dump(mode="json")})
        return fault

    with PageServer(folder, port, take_answer) as server:
        print(f"「{point.title}」を決めるページ: {server.url}", flush=True)
        server.serve_forever()
    if progress.usable:
        return f"答えを変えました。run に --rerun-from {progress.stage.name} を付けて流してください"
    return "答えを保存しました。run でもう一度流すと、続きから進みます"


def _require_finished(progresses: Sequence[StageProgress]) -> StageProgress:
    """答えを使う工程の、前の工程が全部済んでいることを確かめる。"""
    [*before, progress] = progresses
    unfinished = [earlier.stage for earlier in before if not earlier.usable]
    if unfinished:
        raise PipelineError(
            f"前の {unfinished[0].name}（{unfinished[0].title}）がまだ済んでいません。"
            "先に run で流してください"
        )
    return progress
