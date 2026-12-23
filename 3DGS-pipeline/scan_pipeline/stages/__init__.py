"""工程の一覧。この順に流す。"""

from scan_pipeline.stages import camera_positions, photo_selection, photo_set, position_repair
from scan_pipeline.workflow.stage import Stage

STAGES: tuple[Stage, ...] = (
    *photo_selection.STAGES,
    *camera_positions.STAGES,
    *position_repair.STAGES,
    *photo_set.STAGES,
)
