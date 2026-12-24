"""工程の一覧。この順に流す。"""

from scan_pipeline.stages import photo_selection
from scan_pipeline.workflow.stage import Stage

STAGES: tuple[Stage, ...] = (*photo_selection.STAGES,)
