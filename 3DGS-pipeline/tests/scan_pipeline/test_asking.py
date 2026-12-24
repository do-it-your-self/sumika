import json
import math
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from queue import Queue
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import pytest
from PIL import Image

from scan_pipeline.answer_pages import asking
from scan_pipeline.answer_pages.land_page import make_land_page
from scan_pipeline.answer_pages.server import PageServer
from scan_pipeline.decisions.saved_answers import read_answer
from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.stages.objects_to_keep import STAGES
from scan_pipeline.workflow.run_lock import hold_folders
from scan_processing.labels.files import read_labels, write_labels
from tests.scan_pipeline.labeled_house import (
    FAR_CHAIR,
    LAND,
    NEAR_CHAIR,
    OUTSIDE_CHAIR,
    WINDOW_ID,
    LabeledHouse,
)


@pytest.fixture
def house(work_dir: Path) -> LabeledHouse:
    return LabeledHouse(work_dir)


class Page:
    """開いているページ。"""

    def __init__(self, url: str, finished: Future[str]):
        self.url = url
        self.finished = finished

    def read(self, name: str) -> bytes:
        with urlopen(self.url + name, timeout=10) as reply:
            return reply.read()

    def values(self) -> dict[str, Any]:
        return json.loads(self.read("page.json"))

    def send(self, answer: dict[str, Any]) -> str | None:
        """答えを送り、使えなければ、その理由を返す。"""
        headers = {"Content-Type": "application/json"}
        request = Request(self.url + "answer", json.dumps(answer).encode(), headers)
        try:
            with urlopen(request, timeout=10) as reply:
                return json.load(reply)["fault"]
        except HTTPError as error:
            return json.load(error)["fault"]


@pytest.fixture
def open_page(house: LabeledHouse, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable]:
    opened = []
    with ThreadPoolExecutor() as pool:

        def open_for(name: str, text: str = "") -> Page:
            servers = Queue()

            def serve(*arguments: Any) -> PageServer:
                server = PageServer(*arguments)
                servers.put(server)
                return server

            monkeypatch.setattr(asking, "PageServer", serve)
            finished = pool.submit(asking.ask_person, STAGES, house.settings(text), name, 0)
            # 用意の途中で止まったら、待たずに、その理由を出す
            finished.add_done_callback(lambda _: servers.put(None))
            server = servers.get(timeout=30)
            if server is None:
                finished.result()
            opened.append(server)
            return Page(server.url, finished)

        yield open_for
        for server in opened:
            server.shutdown()


def test_the_range_is_drawn_on_the_house_seen_from_above(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    page = open_page("land_range")
    values = page.values()
    assert values["answer"] == {"corners": []}
    assert "敷地の範囲" in page.read("").decode()
    for name in ("page.css", "answer.js"):
        assert page.read(name)
    (house.work_dir / "plan.png").write_bytes(page.read("plan.png"))
    with Image.open(house.work_dir / "plan.png") as plan:
        assert plan.size == (values["size_px"], values["size_px"])
        rows, columns = np.nonzero((np.asarray(plan) != 255).any(2))
    # 椅子と窓は、地面より 0.5 m から 0.8 m 上にある。地面は x が −1〜1、z が −3〜−1
    left = values["left_m"] + columns.min() * values["metres_per_pixel"]
    bottom = values["top_m"] + rows.max() * values["metres_per_pixel"]
    assert (left, bottom) == pytest.approx((-1, -1), abs=0.05)

    assert "3 つ以上" in page.send({"corners": LAND[:2]})
    assert "corners.0.0: " in page.send({"corners": [[math.nan, 0], *LAND]})
    assert read_answer(house.version, "land_range") is None
    assert page.send({"corners": LAND}) is None
    message = "答えを保存しました。run でもう一度流すと、続きから進みます"
    assert page.finished.result(timeout=10) == message
    assert read_answer(house.version, "land_range")["corners"] == LAND
    made = {path.name for path in (house.version / "review").iterdir()}
    assert made == {"land_range", "land_range.json"}
    with pytest.raises(NeedsPerson, match="object_review"):
        house.run()


@pytest.mark.parametrize(
    ("ground_name", "left_m"),
    [
        # 地面は x が −1 から、窓は −0.6 から始まる。窓を地面とみなすと、0.7 m 下の地面は描かない
        ("window", -0.6),
        # 地面の名前が付いた粒が無ければ、一番低い所から描く
        ("roof", -1),
    ],
)
def test_the_plan_starts_at_the_height_of_the_ground(
    house: LabeledHouse, ground_name: str, left_m: float
) -> None:
    folder = house.version / "labels" / "split"
    splats = read_labels(folder)
    renamed = {"ground": "wall", ground_name: "ground"}
    labels = [
        label.model_copy(update={"name": renamed.get(label.name, label.name)})
        for label in splats.table.labels
    ]
    table = splats.table.model_copy(update={"labels": labels})
    write_labels(folder, replace(splats, table=table))
    page = make_land_page(house.settings(), house.work_dir)
    with Image.open(house.work_dir / "plan.png") as plan:
        columns = np.nonzero((np.asarray(plan) != 255).any(2))[1]
    left = page.shown["left_m"] + columns.min() * page.shown["metres_per_pixel"]
    assert left == pytest.approx(left_m, abs=0.05)


def test_the_page_is_not_made_while_the_stages_run(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    with (
        hold_folders([house.version]),
        pytest.raises(PipelineError, match="ほかで流れています"),
    ):
        open_page("land_range")


def test_the_objects_are_shown_by_name_with_their_photos(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    house.answer_land(LAND)
    with pytest.raises(NeedsPerson):
        house.run()
    page = open_page("object_review")
    values = page.values()
    assert values["answer"] == {"keep": []}
    assert [
        (label["name"], [each["id"] for each in label["objects"]]) for label in values["labels"]
    ] == [("窓", [WINDOW_ID]), ("椅子", [NEAR_CHAIR, FAR_CHAIR])]
    [window] = values["labels"][0]["objects"]
    assert len(window["photos"]) == 3
    with Image.open(BytesIO(page.read(window["photos"][0]))) as photo:
        # 幅 6 画素、高さ 5 画素に写っている窓の、まわりを 6 割ずつ残す
        assert photo.size == (14, 11)

    assert "物の番号にありません" in page.send({"keep": [OUTSIDE_CHAIR]})
    assert page.send({"keep": [WINDOW_ID]}) is None
    page.finished.result(timeout=10)
    house.run()

    # 答え直すときは、前の答えから始める
    again = open_page("object_review")
    assert again.values()["answer"]["keep"] == [WINDOW_ID]
    assert again.send({"keep": [WINDOW_ID, NEAR_CHAIR]}) is None
    message = "答えを変えました。run に --rerun-from object_review を付けて流してください"
    assert again.finished.result(timeout=10) == message
    house.run(rerun_from="object_review")


def test_an_answer_about_other_objects_is_not_shown(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    house.answer_land(LAND)
    with pytest.raises(NeedsPerson):
        house.run()
    house.answer_objects([WINDOW_ID])
    house.run()
    house.answer_land([])
    with pytest.raises(NeedsPerson):
        house.run(rerun_from="land")
    assert open_page("object_review").values()["answer"] == {"keep": []}


def test_the_stages_before_must_be_finished(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    with pytest.raises(PipelineError, match="前の land（敷地の範囲の入力）がまだ済んでいません"):
        open_page("object_review")


def test_an_answer_in_the_settings_file_is_not_hidden(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    """ページで答えても、設定のファイルの答えのほうが使われるので、先に消してもらう。"""
    text = '[answers.land_range]\nmaterial = "0"\nreason = "図面"\ncorners = []'
    house.answer_land(LAND)
    with pytest.raises(PipelineError, match=r"設定のファイルに \[answers.land_range\] があります"):
        open_page("land_range", text)


def test_the_reference_scan_must_be_there_to_answer_again(
    house: LabeledHouse, open_page: Callable[..., Page]
) -> None:
    """済んだあとで片づけても流せるので、答え直すときに初めて要る。"""
    house.answer_land(LAND)
    reference = house.settings().inputs.reference
    reference.rename(reference.with_name("away"))
    with pytest.raises(PipelineError, match="reference に戻してください"):
        open_page("land_range")


def test_a_broken_answer_is_pointed_out(house: LabeledHouse) -> None:
    house.answer_land(LAND)
    (house.version / "review" / "land_range.json").write_text("{", encoding="utf-8")
    with pytest.raises(PipelineError, match="land_range.json を読めません"):
        house.settings()
