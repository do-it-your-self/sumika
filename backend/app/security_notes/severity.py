"""窓やドアに外から届くまでの高さで、重さを決める。"""

from collections.abc import Iterable
from dataclasses import dataclass

from app.security_notes.schemas import Severity
from app.settings import settings


@dataclass(frozen=True)
class Foothold:
    """窓やドアの下の、屋外の地面に立っている、上に乗れる物。"""

    name: str
    top_m: float
    """地面から、物の上端までの高さ。"""
    gap_m: float
    """物の上端から、窓やドアの下端までの高さ。"""


def height_to_climb(above_ground_m: float, footholds: Iterable[Foothold]) -> float:
    """一度に上がる高さ。足場を使うときは、足場に上がる高さと、そこから上がる高さの、大きいほう。"""
    return min([above_ground_m, *(max(foothold.top_m, foothold.gap_m) for foothold in footholds)])


def severity_of(height_m: float) -> Severity:
    if height_m <= settings.security_high_max_height_m:
        return "high"
    if height_m <= settings.security_medium_max_height_m:
        return "medium"
    return "low"
