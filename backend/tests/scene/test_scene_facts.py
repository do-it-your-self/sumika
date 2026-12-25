from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.sample_scan import SampleScan, save_sample_scan

pytestmark = pytest.mark.usefixtures("logged_in", "listed_sample")


def test_scene_facts_gather_levels_openings_and_relations(
    client: TestClient, session: Session, sample: SampleScan, image_dir: Path
):
    save_sample_scan(session, "other-house", image_dir)

    scene = client.get("/api/scans/sample-house/scene-facts").json()

    assert scene["scan"] == client.get("/api/scans/sample-house").json()

    [level] = scene["levels"]
    assert (level["id"], level["entity_id"]) == (sample.level.id, sample.level.entity_id)
    assert level["ref"] == "level:ground"
    assert level["facts"]["level.height_m"]["value"] == 0

    window, door = scene["openings"]
    assert (window["id"], window["object_id"]) == (sample.window_opening.id, sample.window.id)
    assert (window["ref"], window["kind"]) == ("opening:window", "window")
    assert window["label"]["name"] == "window"
    assert window["facts"]["opening.width_m"]["value"] == 2.0
    assert (door["id"], door["relations"]) == (sample.door_opening.id, [])

    near, on_level = window["relations"]
    assert near["kind"] == "near"
    assert near["target"] == {
        "entity_id": sample.tree.entity_id,
        "type": "object",
        "ref": "object:3",
        "object_id": sample.tree.id,
        "label": {"label_id": 3, "name": "tree", "ja": "木", "kind": "object"},
    }
    assert near["facts"]["relation.distance_m"]["value"] == 4.0
    assert on_level["kind"] == "on_level"
    assert on_level["target"] == {
        "entity_id": sample.level.entity_id,
        "type": "level",
        "ref": "level:ground",
        "object_id": None,
        "label": None,
    }
