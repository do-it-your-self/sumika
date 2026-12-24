"""名前が合っている物を、写真を見て選ぶページ。"""

from itertools import chain
from pathlib import Path

from scan_pipeline.answer_pages.page import Page
from scan_pipeline.settings import ScanSettings
from scan_pipeline.stages.objects_to_keep import (
    IN_LAND,
    OBJECT_PHOTOS,
    PHOTOS_OF_OBJECTS,
    list_objects,
)
from scan_pipeline.stages.photo_set import PHOTO_SET
from scan_processing.cameras.photo_set import IMAGES
from scan_processing.images.close_up import cut_out
from scan_processing.labels.files import read_labels
from scan_processing.parallel import map_in_threads

LONGEST_PX = (560, 280, 280)
"""物 1 つにつき見せる写真の、長い辺。1 枚目を大きく見せる。"""


def make_object_page(settings: ScanSettings, folder: Path) -> Page:
    version = settings.folders.version
    table = read_labels(version / IN_LAND).table
    photos = PHOTOS_OF_OBJECTS.validate_json((version / OBJECT_PHOTOS).read_bytes(), strict=False)
    taken = settings.folders.cameras / PHOTO_SET / IMAGES
    close_ups = {
        number: [
            (taken / photo.photo, photo.box_px, folder / f"{number}-{rank}.jpg", longest_px)
            for rank, (photo, longest_px) in enumerate(zip(chosen, LONGEST_PX, strict=False), 1)
        ]
        for number, chosen in photos.items()
    }
    for _ in map_in_threads(lambda each: cut_out(*each), chain(*close_ups.values())):
        pass
    labels = []
    for label in table.labels:
        # 粒の多い物ほど、名前が合っているかを見分けやすい
        objects = sorted(
            (each for each in table.objects if each.label == label.id),
            key=lambda each: -each.splats,
        )
        if objects:
            shown = [
                {"id": each.id, "photos": [output.name for _, _, output, _ in close_ups[each.id]]}
                for each in objects
            ]
            labels.append({"name": label.ja, "objects": shown})
    return Page(list_objects(table), {"labels": labels}, {"keep": []})
