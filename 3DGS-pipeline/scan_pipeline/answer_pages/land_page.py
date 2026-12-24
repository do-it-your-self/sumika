"""敷地の角を、真上から見た図の上で選ぶページ。"""

from pathlib import Path

import numpy as np

from scan_pipeline.answer_pages.page import Page
from scan_pipeline.settings import ScanSettings
from scan_pipeline.stages.object_labels import SPLIT
from scan_pipeline.stages.objects_to_keep import describe_land
from scan_pipeline.stages.web_splat import WEB_SPLATS
from scan_processing.labels.files import read_labels
from scan_processing.splats.plan import SIZE_PX, draw_plan
from scan_processing.splats.ply import read_splats

GROUND_NAMES = {"ground", "lawn", "deck", "floor"}
LOW_PERCENTILE = 5


def make_land_page(settings: ScanSettings, folder: Path) -> Page:
    version = settings.folders.version
    splats = read_splats(version / WEB_SPLATS)
    labels = read_labels(version / SPLIT)
    ground = [label.id for label in labels.table.labels if label.name in GROUND_NAMES]
    on_ground = np.isin(labels.labels, ground)
    if not on_ground.any():
        on_ground[:] = True
    plan = draw_plan(splats, float(np.percentile(splats["y"][on_ground], LOW_PERCENTILE)))
    plan.picture.save(folder / "plan.png")
    shown = {
        "size_px": SIZE_PX,
        "left_m": plan.left_m,
        "top_m": plan.top_m,
        "metres_per_pixel": plan.metres_per_pixel,
    }
    return Page(describe_land(settings.inputs), shown, {"corners": []})
