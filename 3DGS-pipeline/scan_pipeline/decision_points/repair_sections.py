"""撮影位置を直すとき、自分の目印だけでは動かし方の決まらない区間を、どうするか。"""

from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.cameras.sections import CLOSE_M

# 動かし方を使うには、この枚数以上の目印が重なっていないといけない
MIN_LANDMARKS = 2


class MoveChoice(BaseModel, frozen=True):
    """動かし方の候補。"""

    fit_of: list[int]
    """どの区間に写っている目印から求めたか。空なら、今の場所のまま動かさない。"""
    landmarks: int
    close: int
    """landmarks のうち、この候補で動かすと、分かっている位置に重なる枚数。"""
    turn_deg: float
    scale: float
    misses_m: list[float]
    """動かしたあとの、この区間を一番多く写した目印の、分かっている位置からのずれ。"""


class UnplacedSection(BaseModel, frozen=True):
    section: int
    start_s: float
    end_s: float
    photos: int
    choices: list[MoveChoice]


class UnplacedSections(BaseModel, frozen=True):
    sections: list[UnplacedSection]
    close_m: float
    """ずれがこの距離以内なら、重なったと見なす。"""
    drop_below: int
    """写真がこれより少なければ、捨ててよい。"""


class Placement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    section: int
    action: Literal["move", "drop", "keep"]
    fit_of: list[int]
    """move のとき、使う候補の fit_of。ほかのときは空にする。"""


class Placements(Answer):
    placements: list[Placement]


def _judge_by_rule(unplaced: UnplacedSections) -> Placements:
    placements = [_place(section, unplaced) for section in unplaced.sections]
    actions = [placement.action for placement in placements]
    reason = (
        f"動かし方の決まらない {len(actions)} 個の区間のうち、{actions.count('move')} 個は、"
        f"目印が {unplaced.close_m} m 以内に重なる動かし方があるので動かし、"
        f"{actions.count('drop')} 個は {unplaced.drop_below} 枚に満たないので捨て、"
        f"{actions.count('keep')} 個は確かめられないまま残す"
    )
    return Placements(placements=placements, reason=reason)


def _place(section: UnplacedSection, unplaced: UnplacedSections) -> Placement:
    fitting = [choice for choice in section.choices if _fits(section, choice, unplaced.close_m)]
    if fitting:
        best = max(fitting, key=lambda choice: choice.close)
        return Placement(section=section.section, action="move", fit_of=best.fit_of)
    if section.photos < unplaced.drop_below:
        return Placement(section=section.section, action="drop", fit_of=[])
    return Placement(section=section.section, action="keep", fit_of=[])


def _fits(section: UnplacedSection, choice: MoveChoice, close_m: float) -> bool:
    if section.section in choice.fit_of:
        # この区間の目印も入れて求めてあるので、合わない目印のほうが多くなければよい
        return not choice.misses_m or median(choice.misses_m) <= close_m
    return len(choice.misses_m) >= MIN_LANDMARKS and max(choice.misses_m) <= close_m


def _find_fault(unplaced: UnplacedSections, answer: Placements) -> str | None:
    wanted = sorted(section.section for section in unplaced.sections)
    if sorted(placement.section for placement in answer.placements) != wanted:
        return f"区間 {wanted} の 1 つずつに、どうするかを決めてください"
    sections = {section.section: section for section in unplaced.sections}
    for placement in answer.placements:
        if placement.action == "move":
            section = sections[placement.section]
            chosen = [choice for choice in section.choices if choice.fit_of == placement.fit_of]
            # 規則より緩い、動かし方を求めるときと同じ基準までは、任せる
            if not chosen or not _fits(section, chosen[0], CLOSE_M):
                return (
                    f"区間 {placement.section} の目印は、fit_of が {placement.fit_of} の動かし方"
                    "では重なりません"
                )
    return None


def _ask(unplaced: UnplacedSections) -> Question:
    return Question(
        "家の中を歩いて撮った動画の写真から撮影位置を計算しましたが、道筋の一部が、間違った場所に、"
        "間違った大きさで置かれています。そこで、道筋を位置の飛ぶ所で区間に分け、区間ごとに、位置の"
        "分かっている目印の写真に重なるように動かします。\n"
        "sections は、自分の目印が足りず、動かし方を決められない区間です。choices は、当てはめて"
        "みた動かし方です。fit_of はどの区間の目印から求めたか（空のものは、今の場所のまま"
        "動かしません）、landmarks はその目印の枚数、close はそのうち重なった枚数、misses_m は、"
        "その動かし方で動かしたときに、この区間を写した目印が、分かっている位置からどれだけずれるか"
        "（m）です。\n\n"
        f"{unplaced.model_dump_json(indent=1)}\n\n"
        "sections のそれぞれについて、action を 1 つ選んでください。\n"
        "- move: choices のどれかを使う。fit_of に、使う候補の fit_of を書く。この区間の目印を"
        f"使わずに求めた候補を選んでよいのは、misses_m が {MIN_LANDMARKS} つ以上あって、どれも"
        "小さいときだけ\n"
        "- drop: その区間の写真を捨てる。fit_of は空にする\n"
        "- keep: 確かめられないまま、今の場所に残す。fit_of は空にする\n"
        "目印で確かめられない区間は、前後の区間が合っていても、どこにどんな大きさで置かれているか"
        "分かりません。残すと、間違った場所から見た写真で、家の 3D モデルを学習してしまいます。"
        "数秒分の写真が無くなっても、影響は小さいです。だから、根拠の無い区間は、写真が drop_below "
        "枚より少なければ捨て、多いときだけ残してください（枚数は、区間ごとに数えます。残すと、"
        "先へ進む前に、人が見て決めます）。\n"
        "reason には、そう決めた理由を、値を挙げて 1、2 文で書いてください。"
    )


REPAIR_SECTIONS = DecisionPoint(
    name="repair_sections",
    title="直すとき、動かし方の決まらない区間をどうするか",
    answer_type=Placements,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
    find_fault=_find_fault,
)
