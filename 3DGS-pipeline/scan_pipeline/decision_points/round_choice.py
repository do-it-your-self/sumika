"""2 回の学習のうち、どちらの結果をこのあとの工程で使うか。"""

from typing import Literal

from pydantic import BaseModel

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.training.scoring import SplatScore

MAX_LOSS_DB = 0.1


class RoundScores(BaseModel, frozen=True):
    first: SplatScore
    second: SplatScore


class RoundChoice(Answer):
    use: Literal["first", "second"]


def _judge_by_rule(scores: RoundScores) -> RoundChoice:
    first, second = scores.first.matched_psnr_db, scores.second.matched_psnr_db
    use = "second"
    if second < first - MAX_LOSS_DB:
        use = "first"
    reason = (
        f"明るさをならした PSNR は、1 回目が {first:.2f} dB、2 回目が {second:.2f} dB"
        f"（2 回目は写真の無い所もきれいなので、{MAX_LOSS_DB} dB を超えて悪くならなければ使う）"
    )
    return RoundChoice(use=use, reason=reason)


def _ask(scores: RoundScores) -> Question:
    return Question(
        "家の中を撮った写真から、3D Gaussian Splatting のモデルを 2 回学習しました。1 回目は写真"
        "だけを使いました。2 回目は、1 回目のモデルを人の目の高さから描き、崩れを画像の生成モデルで"
        "直した画面を足して、始めから学習し直しました。写真の無い所はきれいになりますが、実際には"
        "無い模様が混ざることがあります。\n"
        "次の値は、どちらの学習にも使わなかった写真との近さです。PSNR と SSIM は、大きいほど近く、"
        "matched の付く値は、写真ごとの明るさの差をならしてから比べたものです。\n\n"
        f"{scores.model_dump_json(indent=1)}\n\n"
        "このあとの工程で使うほうを、use に first か second で書いてください。"
        "reason には、そう決めた理由を、値を挙げて 1、2 文で書いてください。"
    )


ROUND_CHOICE = DecisionPoint(
    name="round_choice",
    title="1 回目と 2 回目の、どちらの学習の結果を使うか",
    answer_type=RoundChoice,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
)
