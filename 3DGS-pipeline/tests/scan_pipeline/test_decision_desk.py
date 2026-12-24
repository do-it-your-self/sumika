import json
import re
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from scan_pipeline.decisions.claude_judge import ClaudeJudge, ClaudeSettings
from scan_pipeline.decisions.desk import DecisionDesk, mark_material
from scan_pipeline.decisions.point import Answer, Judge
from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.records import api_calls, decisions
from tests.scan_pipeline.fake_claude import FakeClaude
from tests.scan_pipeline.samples import KEEP_OPENING, LAND_RANGE, Opening, Verdict


def _refuse_to_drop_a_wide_one(opening: Opening, verdict: Verdict) -> str | None:
    if opening.width_m >= 1 and not verdict.keep:
        return "1 m 以上の窓は捨てられません"
    return None


WIDE = Opening(width_m=1.0)
SEEN = mark_material(WIDE)
"""WIDE を見て決めた答えに添える印。"""
KEEP_WIDE_OPENING = replace(KEEP_OPENING, find_fault=_refuse_to_drop_a_wide_one)
OpenDesk = Callable[..., DecisionDesk]


@pytest.fixture
def claude() -> FakeClaude:
    return FakeClaude()


@pytest.fixture
def open_desk(work_dir: Path, claude: FakeClaude) -> OpenDesk:
    settings = ClaudeSettings(
        model="some-model", input_usd_per_million=4, output_usd_per_million=20
    )

    def open_one(
        judge: Judge, answers: dict[str, Any] | None = None, run_id: str = "run-1"
    ) -> DecisionDesk:
        calls = api_calls(work_dir)
        return DecisionDesk(
            stage_run_id=run_id,
            judges={"keep_opening": judge, "drop_opening": judge, "land_range": Judge.HUMAN},
            answers=answers or {},
            records=decisions(work_dir),
            claude=ClaudeJudge(settings, run_id, calls, lambda: 0.0, claude.create_client),
        )

    return open_one


def test_a_rule_decides_and_leaves_its_reason(open_desk: OpenDesk, work_dir: Path) -> None:
    answer = open_desk(Judge.RULE).decide(KEEP_OPENING, Opening(width_m=0.3), "opening:118")
    assert answer == Verdict(keep=False, reason="幅が 0.3 m")
    [record] = decisions(work_dir).read()
    assert record.model_dump(exclude={"context_digest", "created_at"}) == {
        "stage_run_id": "run-1",
        "point": "keep_opening",
        "subject": "opening:118",
        "judge": "rule",
        "answer": {"keep": False},
        "reason": "幅が 0.3 m",
        "context": {"width_m": 0.3},
        "fell_back": None,
        "api_call_id": None,
        "meta": None,
    }


def test_the_digest_tells_whether_the_material_is_the_same(
    open_desk: OpenDesk, work_dir: Path
) -> None:
    for width in (1.0, 1.0, 2.0):
        open_desk(Judge.RULE).decide(KEEP_OPENING, Opening(width_m=width))
    first, second, third = [record.context_digest for record in decisions(work_dir).read()]
    assert first == second != third


def test_waits_for_a_person_who_has_not_answered(open_desk: OpenDesk, work_dir: Path) -> None:
    with pytest.raises(NeedsPerson) as error:
        open_desk(Judge.HUMAN).decide(LAND_RANGE, WIDE)
    message = str(error.value)
    assert "「敷地の範囲」を、人が決めてください" in message
    assert f'[answers.land_range] に material = "{SEEN}" と reason、keep を書いて' in message
    assert "使いません" not in message
    assert '{"width_m":1.0}' in message
    assert decisions(work_dir).read() == []


def test_uses_the_answer_of_a_person(open_desk: OpenDesk, work_dir: Path) -> None:
    answers = {"keep_opening": {"material": SEEN, "keep": False, "reason": "図面に無い"}}
    answer = open_desk(Judge.HUMAN, answers).decide(KEEP_OPENING, WIDE)
    assert answer == Verdict(keep=False, reason="図面に無い")
    [record] = decisions(work_dir).read()
    assert (record.judge, record.answer, record.reason) == ("human", {"keep": False}, "図面に無い")


@pytest.mark.parametrize(
    "given",
    [{"material": SEEN, "keep": True, "reason": "広い"}, {"keep": True, "reason": "広い"}, True],
    ids=["of another material", "without a mark", "not a table"],
)
@pytest.mark.parametrize("subject", ["scan", "opening:1"])
def test_an_answer_is_used_only_for_the_material_it_was_given_for(
    open_desk: OpenDesk, work_dir: Path, given: Any, subject: str
) -> None:
    def decide(answer: Any) -> Verdict:
        answers = {"keep_opening": answer}
        if subject != "scan":
            answers = {"keep_opening": {subject: answer}}
        return open_desk(Judge.HUMAN, answers).decide(KEEP_OPENING, narrower, subject)

    narrower = Opening(width_m=0.9)
    with pytest.raises(NeedsPerson, match="今ある答えは、今の材料を見て決めたもので") as error:
        decide(given)
    assert decisions(work_dir).read() == []
    # 案内された印を添えて答え直すと、使われる
    [mark] = re.findall(r'material = "(\w+)"', str(error.value))
    assert decide({"material": mark, "keep": False, "reason": "狭い"}).reason == "狭い"


def test_names_the_subject_that_a_person_has_to_answer(open_desk: OpenDesk) -> None:
    with pytest.raises(NeedsPerson, match=r'\[answers\.keep_opening\."opening:1"\]'):
        open_desk(Judge.HUMAN).decide(KEEP_OPENING, WIDE, "opening:1")


def test_a_person_answers_for_each_subject(open_desk: OpenDesk) -> None:
    answer = {"material": SEEN, "keep": False, "reason": "図面に無い"}
    answers = {"keep_opening": {"opening:1": answer}}
    desk = open_desk(Judge.HUMAN, answers)
    assert desk.decide(KEEP_OPENING, WIDE, "opening:1").keep is False
    with pytest.raises(NeedsPerson, match=r'\[answers\.keep_opening\."opening:2"\]'):
        desk.decide(KEEP_OPENING, WIDE, "opening:2")


def test_every_missing_answer_of_a_person_is_told_at_once(open_desk: OpenDesk) -> None:
    answer = {"material": SEEN, "keep": False, "reason": "図面に無い"}
    openings = {f"opening:{number}": WIDE for number in (1, 2, 3)}
    desk = open_desk(Judge.HUMAN, {"keep_opening": {"opening:2": answer}})
    with pytest.raises(NeedsPerson) as error:
        desk.decide_each(KEEP_OPENING, openings)
    asked = re.findall(r'"opening:\d"', str(error.value))
    assert asked == ['"opening:1"', '"opening:3"']

    desk = open_desk(Judge.HUMAN, {"keep_opening": dict.fromkeys(openings, answer)})
    decided = desk.decide_each(KEEP_OPENING, openings)
    assert [*decided] == [*openings]
    assert {(each.judge, each.answer.keep) for each in decided.values()} == {(Judge.HUMAN, False)}


def test_an_answer_tells_who_really_decided(open_desk: OpenDesk, claude: FakeClaude) -> None:
    claude.status = 529
    [decided] = open_desk(Judge.CLAUDE).decide_each(KEEP_OPENING, {"opening:1": WIDE}).values()
    assert decided.judge is Judge.RULE
    assert decided.fell_back


def test_a_wrong_answer_of_a_person_is_pointed_out(open_desk: OpenDesk) -> None:
    answers = {"keep_opening": {"material": SEEN, "keep": "たぶん", "reason": "x"}}
    with pytest.raises(PipelineError) as error:
        open_desk(Judge.HUMAN, answers).decide(KEEP_OPENING, WIDE)
    assert not isinstance(error.value, NeedsPerson)
    assert str(error.value).startswith("設定のファイルの [answers.keep_opening] が正しくありません")
    assert "\nkeep: " in str(error.value)


def test_an_answer_of_a_person_that_does_not_fit_the_material_is_pointed_out(
    open_desk: OpenDesk, work_dir: Path
) -> None:
    def drop(opening: Opening) -> Verdict:
        answer = {"material": mark_material(opening), "keep": False, "reason": "図面に無い"}
        return open_desk(Judge.HUMAN, {"keep_opening": answer}).decide(KEEP_WIDE_OPENING, opening)

    with pytest.raises(PipelineError) as error:
        drop(WIDE)
    assert not isinstance(error.value, NeedsPerson)
    assert "[answers.keep_opening] が、材料と合いません: 1 m 以上の窓は" in str(error.value)
    assert '{"width_m":1.0}' in str(error.value)
    assert decisions(work_dir).read() == []
    assert drop(Opening(width_m=0.9)).keep is False


def test_tells_a_person_what_to_write_in_every_row_of_a_table(open_desk: OpenDesk) -> None:
    class Openings(Answer):
        openings: list[Opening]
        rooms: list[str]

    point = replace(LAND_RANGE, answer_type=Openings)
    with pytest.raises(NeedsPerson) as error:
        open_desk(Judge.HUMAN).decide(point, WIDE)
    assert " と reason、openings（width_m の表の並び）、rooms を書いて" in str(error.value)


def test_claude_decides_and_leaves_its_reason(
    open_desk: OpenDesk, claude: FakeClaude, work_dir: Path
) -> None:
    answer = open_desk(Judge.CLAUDE).decide(KEEP_OPENING, Opening(width_m=0.3), "opening:118")
    assert answer == Verdict(keep=True, reason="写真に窓が写っている")
    assert "幅が 0.3 m の窓を残しますか" in json.dumps(claude.requests, ensure_ascii=False)
    [record] = decisions(work_dir).read()
    assert (record.judge, record.subject, record.fell_back) == ("claude", "opening:118", None)
    assert record.meta == {"model": "some-model-1", "request_id": "req_1"}
    [call] = api_calls(work_dir).read()
    assert (call.label, call.id) == ("keep_opening:opening:118", record.api_call_id)


def test_the_same_question_is_not_asked_twice(
    open_desk: OpenDesk, claude: FakeClaude, work_dir: Path
) -> None:
    first = open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE, "opening:1")
    claude.text = '{"keep": false, "reason": "別の答え"}'
    desk = open_desk(Judge.CLAUDE, run_id="run-2")
    assert desk.decide(KEEP_OPENING, WIDE, "opening:1") == first
    assert len(claude.requests) == 1
    # 後から流した工程の記録からも、使った答えをたどれる
    [asked, reused] = decisions(work_dir).read()
    assert (asked.stage_run_id, reused.stage_run_id) == ("run-1", "run-2")
    changed = {"stage_run_id", "created_at"}
    assert reused.model_dump(exclude=changed) == asked.model_dump(exclude=changed)


@pytest.mark.parametrize(
    ("material", "subject"), [(Opening(width_m=2.0), "opening:1"), (WIDE, "opening:2")]
)
def test_another_material_or_subject_is_asked_anew(
    open_desk: OpenDesk, claude: FakeClaude, material: Opening, subject: str
) -> None:
    open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE, "opening:1")
    claude.text = '{"keep": false, "reason": "別の答え"}'
    answer = open_desk(Judge.CLAUDE).decide(KEEP_OPENING, material, subject)
    assert answer.reason == "別の答え"


def test_an_answer_is_recorded_for_every_decision_that_asks_the_same(
    open_desk: OpenDesk, work_dir: Path
) -> None:
    for point in (KEEP_OPENING, replace(KEEP_OPENING, name="drop_opening")):
        open_desk(Judge.CLAUDE).decide(point, WIDE)
    assert [record.point for record in decisions(work_dir).read()] == [
        "keep_opening",
        "drop_opening",
    ]


def test_the_rule_steps_in_when_claude_cannot_answer(
    open_desk: OpenDesk, claude: FakeClaude, work_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    claude.stop_reason = "refusal"
    answer = open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE)
    assert answer == Verdict(keep=True, reason="幅が 1.0 m")
    [record] = decisions(work_dir).read()
    assert record.judge == "rule"
    assert "refusal" in record.fell_back
    assert [record.api_call_id] == [call.id for call in api_calls(work_dir).read()]
    assert "規則で決めます" in caplog.text


def test_the_rule_does_not_step_in_for_a_wrong_api_key(
    open_desk: OpenDesk, claude: FakeClaude, work_dir: Path
) -> None:
    claude.status = 401
    with pytest.raises(PipelineError, match="ANTHROPIC_API_KEY"):
        open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE)
    assert decisions(work_dir).read() == []


def test_the_rule_steps_in_when_the_answer_of_claude_does_not_fit_the_material(
    open_desk: OpenDesk, claude: FakeClaude, work_dir: Path
) -> None:
    claude.text = '{"keep": false, "reason": "写真に写っていない"}'
    answer = open_desk(Judge.CLAUDE).decide(KEEP_WIDE_OPENING, WIDE)
    assert answer == Verdict(keep=True, reason="幅が 1.0 m")
    [record] = decisions(work_dir).read()
    assert (record.judge, record.answer) == ("rule", {"keep": True})
    assert "1 m 以上の窓は捨てられません" in record.fell_back
    [call] = api_calls(work_dir).read()
    assert record.api_call_id == call.id


def test_claude_is_asked_again_after_the_rule_stepped_in(
    open_desk: OpenDesk, claude: FakeClaude
) -> None:
    claude.status = 500
    open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE)
    claude.status = 200
    assert open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE).reason == "写真に窓が写っている"


def test_an_answer_of_the_rule_is_not_taken_for_one_of_claude(
    open_desk: OpenDesk, claude: FakeClaude
) -> None:
    open_desk(Judge.RULE).decide(KEEP_OPENING, WIDE)
    assert open_desk(Judge.CLAUDE).decide(KEEP_OPENING, WIDE).reason == "写真に窓が写っている"
