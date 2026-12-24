from pathlib import Path

from scan_pipeline.decision_points.thumbnail_choice import (
    THUMBNAIL_CHOICE,
    PhotosToChoose,
    PhotoToChoose,
    ThumbnailChoice,
)

SHOWN = PhotosToChoose(
    label="窓",
    photos=[
        PhotoToChoose(
            photo=f"{number}.jpg",
            visible_splats=500 + number,
            agreeing_splats=400 + number,
            in_frame=True,
            picture=f"opening_photos/1-{number}.jpg",
        )
        for number in (7, 8)
    ],
    folder=Path("v1"),
)


def test_the_rule_takes_the_photo_that_shows_it_best() -> None:
    assert THUMBNAIL_CHOICE.rule(SHOWN).photo == "7.jpg"


def test_the_question_shows_every_photo_in_order() -> None:
    question = THUMBNAIL_CHOICE.question(SHOWN)
    assert question.images == (Path("v1/opening_photos/1-7.jpg"), Path("v1/opening_photos/1-8.jpg"))
    for value in ("この窓を", "7.jpg", "8.jpg", "508", "407"):
        assert value in question.text


def test_only_a_photo_that_was_shown_can_be_chosen() -> None:
    def find_fault(photo: str) -> str | None:
        return THUMBNAIL_CHOICE.find_fault(SHOWN, ThumbnailChoice(photo=photo, reason="近い"))

    assert find_fault("8.jpg") is None
    assert "9.jpg は、候補の写真にありません" in find_fault("9.jpg")
