"""求めた撮影位置のまま、先へ進んでよいか。"""

from collections.abc import Sequence

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.cameras.alignment import AlignmentCheck, SectionCheck, Stretch

# 道筋の一部だけが間違った場所に置かれても、全体の割合や平均はよく見える。だから、写真が正しい場所に
# あるかを、道筋の区間ごとと、写真 1 枚ごとの、2 通りで見る。
# うまく計算できた動画でも、暗い所などの数 % は位置が求まらない。10 % なら、部屋 1 つ分が無いのかも
# しれない
MIN_PLACED_SHARE = 0.9
# 目印が少ないと、ずれていても分からない所が増える
MIN_LANDMARKS = 30
# 位置の飛んだ写真が数枚ずつ残ることはあるが、まとまった区間は、分からないまま進めない
MIN_SURE_SHARE = 0.98
MAX_UNSURE_PHOTOS = 50
# 区間の中で少しずつずれていくと、区間の全体のずれには出ないので、写真ごとにも見る。目印も、
# 同じ模様がくり返す所などでは 1 割ほどが間違った場所に置かれるが、写真ごとに多いほうを採れば、
# 打ち消される
MAX_DOUBTFUL_SHARE = 0.05
SHOWN_PLACES = 3


class AlignmentAcceptance(Answer):
    accept: bool
    """この撮影位置のまま、先へ進んでよいか。"""


def is_walk_in_place(check: AlignmentCheck) -> bool:
    """歩いた道筋が、わずかな写真を除いて、正しい場所にあると分かっているか。

    ずれていると分かった区間は、写真が少なくても直せるので、1 つも見逃さない。
    """
    away = [section for section in check.sections if not section.in_place]
    unsure = [section.photos for section in away]
    return (
        all(section.off_m is None for section in away)
        and check.photos_placed - sum(unsure) >= MIN_SURE_SHARE * check.photos_placed
        and max(unsure, default=0) <= MAX_UNSURE_PHOTOS
    )


def _judge_by_rule(check: AlignmentCheck) -> AlignmentAcceptance:
    unsure = [section for section in check.sections if not section.in_place]
    sure = check.photos_placed - sum(section.photos for section in unsure)
    accept = (
        check.photos_placed >= MIN_PLACED_SHARE * check.photos
        and check.landmarks >= MIN_LANDMARKS
        and is_walk_in_place(check)
        and check.photos_doubtful <= MAX_DOUBTFUL_SHARE * check.photos_checked
    )
    reason = (
        f"動画の写真 {check.photos} 枚のうち {check.photos_placed} 枚"
        f"（{check.photos_placed / check.photos:.1%}）の位置が求まり、そのうち {sure} 枚"
        f"（{sure / check.photos_placed:.1%}）は正しい場所にあると分かった。"
        f"目印は {check.landmarks} 枚の位置が求まり、目印と同じ点を写した写真 "
        f"{check.photos_checked} 枚のうち {check.photos_doubtful} 枚"
        f"（{check.photos_doubtful / check.photos_checked:.1%}）では、外れた目印のほうが多い"
        f"（受け入れる基準は、順に {MIN_PLACED_SHARE:.0%} 以上、{MIN_SURE_SHARE:.0%} 以上で"
        f"分からない所が続くのは {MAX_UNSURE_PHOTOS} 枚まで、ずれていると分かった所は無し、"
        f"{MIN_LANDMARKS} 枚以上、"
        f"{MAX_DOUBTFUL_SHARE:.0%} 以下）"
    )
    if check.unplaced:
        reason += f"。位置が求まらないのは、{list_places(check.unplaced)}"
    if unsure:
        reason += f"。正しい場所にあると分からないのは、{list_places(unsure)}"
    return AlignmentAcceptance(accept=accept, reason=reason)


def list_places(places: Sequence[Stretch]) -> str:
    """写真の多い所から順に並べる。"""
    longest = sorted(places, key=lambda place: place.photos, reverse=True)
    listed = "、".join(_describe_place(place) for place in longest[:SHOWN_PLACES])
    if len(places) > SHOWN_PLACES:
        listed += f" など {len(places)} か所"
    return listed


def _describe_place(place: Stretch) -> str:
    text = f"動画の {place.start_s}〜{place.end_s} 秒の {place.photos} 枚"
    if place.start_s == place.end_s:
        text = f"動画の {place.start_s} 秒の {place.photos} 枚"
    if not isinstance(place, SectionCheck):
        return text
    if place.off_m is None:
        return f"{text}（目印が足りない）"
    return f"{text}（{place.off_m} m・{place.turn_deg} 度ずれている）"


def _ask(check: AlignmentCheck) -> Question:
    return Question(
        "家の中を歩いて撮った動画の写真から撮影位置を計算し、位置と向きがメートルで分かっている"
        "目印の写真に重なるように、全体の大きさ・向き・位置を合わせました。\n"
        "次の値は、撮影位置が目印にどれだけ合っているかです。\n"
        "- photos は動画の写真の枚数、photos_placed はそのうち位置が求まった枚数、unplaced は位置の"
        "求まらない写真が続く所です\n"
        "- sections は、歩いた道筋を、位置が急に飛ぶ所や、位置の求まらない写真が続く所で区切った"
        "ものです。in_place は、正しい場所にあると分かったか、off_m と turn_deg は、その区間が"
        "丸ごと、正しい場所からどれだけずれているかです。その区間を写した目印が足りず、"
        "ずれが分からないときは null です\n"
        "- photos_checked は目印と同じ点を写した動画の写真の枚数、photos_doubtful はそのうち、"
        "同じ点を写した目印に、間違った場所にあるもののほうが多い枚数です\n"
        "- landmarks_tried は目印の枚数、landmarks はそのうち位置が求まった枚数、close はさらに"
        "そのうち、ずれが close_m（m）以内の枚数です。of_close の付く値はその目印だけのずれ、"
        "付かない値は位置が求まった全部の目印のずれ、worst はずれの大きい目印です\n\n"
        f"{check.model_dump_json(indent=1)}\n\n"
        "歩いた道筋の一部が、間違った場所に、間違った大きさで置かれることがあります。"
        "そのときは、in_place が false の区間ができるか、photos_doubtful が増えます。"
        "数枚だけなら影響は小さいです。"
        "反対に、道筋は正しくても、同じ模様がくり返す所などで、目印のほうが間違った場所に置かれる"
        "ことがあります。そのときは、目印のずれが大きくても、photos_doubtful は増えません。\n"
        "この撮影位置から家の 3D モデルを作り、窓や部屋の寸法を数 cm の誤差で測ります。"
        "ずれたまま先へ進むと、寸法も、写真と物の結び付きも間違います。位置の求まらない写真が多いと、"
        "その場所が 3D モデルから抜けます。\n"
        "この撮影位置のまま先へ進んでよければ accept を true に、直すか、人が見たほうがよければ "
        "false にしてください。reason には、そう決めた理由を、値を挙げて 1、2 文で書いてください。"
    )


ALIGNMENT_ACCEPTANCE = DecisionPoint(
    name="alignment_acceptance",
    title="位置合わせを受け入れるか",
    answer_type=AlignmentAcceptance,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
)
