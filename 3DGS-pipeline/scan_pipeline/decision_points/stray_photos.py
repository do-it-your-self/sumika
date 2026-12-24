"""撮影位置を直したあとで、道筋から外れた写真のどれを、学習に使わないか。"""

from pydantic import BaseModel, NonNegativeInt

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.cameras.strays import AWAY_M, SPAN_S


class StrayRun(BaseModel, frozen=True):
    """前後の写真の真ん中の位置から離れている、ひと続きの写真。"""

    photos: int
    start_s: float
    end_s: float
    away_m: float
    """真ん中の位置からの距離の、中央値。"""
    gap_before_s: float
    """1 つ前の写真を撮ってからの時間。"""
    step_before_m: float
    """1 つ前の写真からの距離。"""
    gap_after_s: float
    step_after_m: float
    from_reference_m: float
    """基準のスキャンで歩いた道筋からの距離の、中央値。"""


class StrayRuns(BaseModel, frozen=True):
    runs: list[StrayRun]
    isolated_s: float
    """前後の写真との間がこれより空いていれば、道筋から切り離されていると見なす。"""
    max_photos: int
    """これより長く続くものは、道筋の一部と見なす。"""


class StraysToLeaveOut(Answer):
    leave_out: list[NonNegativeInt]
    """学習に使わないものの、runs の番号。"""


def _judge_by_rule(strays: StrayRuns) -> StraysToLeaveOut:
    leave_out = [
        number
        for number, run in enumerate(strays.runs)
        if min(run.gap_before_s, run.gap_after_s) > strays.isolated_s
        and run.photos <= strays.max_photos
    ]
    reason = (
        f"離れた写真の {len(strays.runs)} か所のうち {len(leave_out)} か所は、前後の写真との間が "
        f"{strays.isolated_s} 秒より空き、{strays.max_photos} 枚以下しか続かない。ほかは、歩いて"
        "行って戻った所のように、前後の写真から続いている"
    )
    return StraysToLeaveOut(leave_out=leave_out, reason=reason)


def _find_fault(strays: StrayRuns, answer: StraysToLeaveOut) -> str | None:
    unknown = sorted(set(answer.leave_out) - set(range(len(strays.runs))))
    if unknown:
        return f"leave_out の {unknown[0]} は、離れた写真の番号にありません"
    return None


def _ask(strays: StrayRuns) -> Question:
    return Question(
        "家の中を歩いて撮った動画の写真の撮影位置を、直して計算し直しました。runs は、前後 "
        f"{SPAN_S:g} 秒の写真の真ん中の位置から {AWAY_M:g} m より離れている、ひと続きの写真です。"
        "away_m はその距離（m）、gap は前後の写真との間の時間（秒）、step は前後の写真との間の距離"
        "（m）、from_reference_m は、同じ家を別に撮ったときに歩いた道筋からの距離（m）です。\n\n"
        f"{strays.model_dump_json(indent=1)}\n\n"
        "間違った場所に置かれた写真は、まわりの写真がもう外されているので前後の時間が空き、前後の"
        "写真から何 m も飛びます。歩いて行って戻っただけなら、前後の時間も距離も小さく、つながって"
        "います。\n"
        "学習に使わないほうがよいものの番号（runs の 0 から）を、leave_out に並べてください。"
        "無ければ空にします。正しい写真を少し外しても影響は小さく、間違った場所の写真を残すと、"
        "写っている所がぼやけます。isolated_s と max_photos は、規則で決めるときに使う値で、"
        "参考です。\n"
        "reason には、そう決めた理由を、値を挙げて 1、2 文で書いてください。"
    )


STRAY_PHOTOS = DecisionPoint(
    name="stray_photos",
    title="直したあと、道筋から外れた写真のどれを使わないか",
    answer_type=StraysToLeaveOut,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
    find_fault=_find_fault,
)
