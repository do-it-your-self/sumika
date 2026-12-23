"""工程の一覧。この順に流す。"""

from scan_pipeline.stages import camera_positions, photo_selection, photo_set
from scan_pipeline.workflow.stage import Stage

STAGES: tuple[Stage, ...] = (
    *photo_selection.STAGES,
    *camera_positions.STAGES,
    *photo_set.STAGES,
)
