from scan_processing.labels.catalog import LabelGroup, LabelKind, read_known_labels


def test_every_known_label_can_be_told_apart() -> None:
    labels = read_known_labels()
    for item in ("id", "name", "ja", "prompt"):
        assert len({getattr(label, item) for label in labels}) == len(labels), item


def test_openings_and_outer_surfaces_are_always_searched() -> None:
    labels = {label.name: label for label in read_known_labels()}
    for name in ("window", "door", "wall", "floor", "ground"):
        assert labels[name].group is LabelGroup.ALWAYS
    assert labels["wall"].kind is LabelKind.SURFACE
    assert labels["window"].kind is LabelKind.OBJECT
