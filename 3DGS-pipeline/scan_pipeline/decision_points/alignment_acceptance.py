from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.cameras.alignment import AlignmentCheck

# 道筋の大きな部分が、間違った場所に置かれたまま進むのを止めるための値。
# 数 cm の誤差で寸法を測るので、目印はほとんど重なるはずだが、うまく合ったときでも、暗い所などの
# 数 % は外れる。close_m を少し超えただけの目印は 15 % まで、MAX_POSITION_M か MAX_ROTATION_DEG を
# 超えて外れた目印は 10 % までなら、道筋ではなく、その目印の誤差とみなす。
# 30 枚は、1 枚の違いで割合が 3 % くらいしか変わらない枚数
MIN_LANDMARKS = 30
MIN_CLOSE_SHARE = 0.85
MAX_POSITION_M = 0.25
MAX_ROTATION_DEG = 5.0


class AlignmentAcceptance(Answer):
    accept: bool
    """この撮影位置のまま、先へ進んでよいか。"""


def _judge_by_rule(check: AlignmentCheck) -> AlignmentAcceptance:
    share = check.close / check.landmarks
    accept = (
        check.landmarks >= MIN_LANDMARKS
        and share >= MIN_CLOSE_SHARE
        and check.position_m.p90 <= MAX_POSITION_M
        and check.rotation_deg.p90 <= MAX_ROTATION_DEG
    )
    reason = (
        f"目印 {check.landmarks_tried} 枚のうち {check.landmarks} 枚の位置が求まり、"
        f"その {share:.0%} が {check.close_m} m 以内に重なり、"
        f"90 % が {check.position_m.p90} m・{check.rotation_deg.p90} 度以内に入る"
        f"（受け入れる基準は、{MIN_LANDMARKS} 枚以上、{MIN_CLOSE_SHARE:.0%} 以上、"
        f"{MAX_POSITION_M} m 以内、{MAX_ROTATION_DEG} 度以内）"
    )
    return AlignmentAcceptance(accept=accept, reason=reason)


def _ask(check: AlignmentCheck) -> Question:
    return Question(
        "家の中を歩いて撮った動画の写真から撮影位置を計算し、位置と向きがメートルで分かっている"
        "目印の写真に重なるように、全体の大きさ・向き・位置を合わせました。\n"
        "次の値は、目印の写真が、分かっている位置と向きからどれだけずれているかです。"
        "photos は動画の写真の枚数、photos_placed はそのうち位置が求まった枚数、"
        "landmarks_tried は目印の枚数、landmarks はそのうち位置が求まった枚数、"
        "close はさらにそのうち、ずれが close_m（m）以内の枚数、"
        "of_close の付く値はその写真だけのずれ、付かない値は位置が求まった全部の目印のずれ、"
        "worst はずれの大きい写真です。\n\n"
        f"{check.model_dump_json(indent=1)}\n\n"
        "歩いた道筋の一部が、間違った場所に、間違った大きさで置かれることがあります。"
        "そのときは、of_close の付く値が小さくても、全部の目印のずれは大きくなります。\n"
        "この撮影位置から家の 3D モデルを作り、窓や部屋の寸法を数 cm の誤差で測ります。"
        "ずれたまま先へ進むと、寸法も、写真と物の結び付きも間違います。\n"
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
