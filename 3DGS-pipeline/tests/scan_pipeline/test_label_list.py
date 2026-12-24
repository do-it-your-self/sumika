from pathlib import Path

import pytest

from scan_pipeline.decision_points.label_list import (
    LABEL_LIST,
    MAX_LABELS,
    LabelChanges,
    LabelsToSearch,
)
from scan_pipeline.decisions.point import Judge
from scan_processing.labels.catalog import LabelKind, NewLabel


def make_label(name: str, prompt: str | None = None) -> NewLabel:
    return NewLabel(name=name, ja="物", kind=LabelKind.OBJECT, prompt=prompt or name)


def make_material(labels: int = 0) -> LabelsToSearch:
    """壁は外せず、机は外せる。labels は、ほかに探す物の数。"""
    others = [make_label(f"other_{number}") for number in range(labels)]
    return LabelsToSearch(
        labels=[make_label("wall"), make_label("desk"), *others],
        fixed=["wall"],
        never=[make_label("clock", "wall clock")],
        photos=["000000.jpg", "000030.jpg"],
        sheet="label_photos.jpg",
        folder=Path("version"),
    )


def make_answer(*add: NewLabel, remove: tuple[str, ...] = ()) -> LabelChanges:
    return LabelChanges(add=[*add], remove=[*remove], reason="写真に写っている")


def test_the_rule_keeps_the_list() -> None:
    material = make_material()
    answer = LABEL_LIST.rule(material)
    assert (answer.add, answer.remove) == ([], [])
    assert "2 個のまま" in answer.reason
    assert LABEL_LIST.find_fault(material, answer) is None


@pytest.mark.parametrize(
    ("answer", "fault"),
    [
        (make_answer(remove=("sofa",)), "sofa は、探す物の名前にありません"),
        (make_answer(remove=("wall",)), "wall は、外せない名前です"),
        (make_answer(make_label("clock")), "clock は、小さすぎるので探さない物です"),
        (make_answer(make_label("timer", "wall clock")), "timer は、小さすぎるので探さない物です"),
        (make_answer(make_label("desk")), "desk は、もうある名前です"),
        (make_answer(make_label("piano"), make_label("piano")), "piano は、もうある名前です"),
    ],
)
def test_refuses_changes_that_do_not_fit_the_list(answer: LabelChanges, fault: str) -> None:
    assert LABEL_LIST.find_fault(make_material(), answer).endswith(fault)


def test_the_list_may_not_grow_too_long() -> None:
    material = make_material(labels=MAX_LABELS - 2)
    piano = make_label("piano")
    assert LABEL_LIST.find_fault(material, make_answer(piano, remove=("desk",))) is None
    assert f"{MAX_LABELS + 1} 個になります" in LABEL_LIST.find_fault(material, make_answer(piano))


def test_asks_with_the_photos_and_the_names() -> None:
    material = make_material()
    question = LABEL_LIST.question(material)
    assert LABEL_LIST.default_judge is Judge.CLAUDE
    assert question.images == (Path("version/label_photos.jpg"),)
    assert "写真 2 枚" in question.text
    assert '"wall clock"' in question.text
    assert "folder" not in material.model_dump()
