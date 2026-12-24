"""窓とドアの呼び名。どの画面でも、同じ窓やドアを同じ番号で呼ぶ。"""

from collections import Counter

from app.scene.schemas import OpeningInScene

OPENING_KINDS = {"window": "窓", "door": "ドア"}


def name_openings(openings: list[OpeningInScene]) -> dict[int, str]:
    """窓とドアの、番号の付いた呼び名を、物の ID で引けるようにして返す。

    窓やドアではないと判定したものは、入れない。
    """
    names: dict[int, str] = {}
    counts: Counter[str] = Counter()
    for opening in openings:
        confirmed = opening.facts.get("opening.confirmed")
        if confirmed is None or confirmed.value != "not_opening":
            counts[opening.kind] += 1
            names[opening.object_id] = f"{OPENING_KINDS[opening.kind]} {counts[opening.kind]}"
    return names
