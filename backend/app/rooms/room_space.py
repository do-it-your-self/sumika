"""部屋の中かどうか。"""

from collections.abc import Sequence

from app.floor_outline import is_inside
from app.rooms.models import Room

# 床からこの高さ（メートル）までを、その部屋の中とみなす
ROOM_HEIGHT = 2.2


def is_in_room(room: Room, point: Sequence[float]) -> bool:
    x, y, z = point
    return 0 <= y - room.floor_height_m <= ROOM_HEIGHT and is_inside(room.outline, x, z)
