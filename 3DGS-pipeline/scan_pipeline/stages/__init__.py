"""工程の一覧。この順に流す。"""

from scan_pipeline.stages import (
    camera_positions,
    object_labels,
    objects_to_keep,
    opening_refinement,
    photo_selection,
    photo_set,
    position_repair,
    scene_values,
    splat_training,
    web_splat,
)
from scan_pipeline.workflow.stage import Stage

STAGES: tuple[Stage, ...] = (
    *photo_selection.STAGES,
    *camera_positions.STAGES,
    *position_repair.STAGES,
    *photo_set.STAGES,
    *splat_training.STAGES,
    *web_splat.STAGES,
    *object_labels.STAGES,
    *objects_to_keep.STAGES,
    *scene_values.STAGES,
    *opening_refinement.STAGES,
)
