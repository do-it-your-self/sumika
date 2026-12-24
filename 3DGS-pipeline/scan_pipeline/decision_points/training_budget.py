"""学習の回数と、粒の数の上限。1 回目と 2 回目で、別々に決める。"""

from pydantic import BaseModel, PositiveInt

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question

ROUNDED_TO = 1_000
STEPS = range(5_000, 400_001)
SPLATS = range(300_000, 10_000_001)


class TrainingPhotos(BaseModel, frozen=True):
    photos: int
    """学習に使う写真の枚数。"""
    uses_per_photo: float
    """写真 1 枚を、何回使うとよいか。"""
    max_splats: int
    """粒の数の上限の目安。"""


class TrainingBudget(Answer):
    steps: PositiveInt
    """学習の回数。1 回に、写真を 1 枚使う。"""
    growth_steps: PositiveInt
    """粒を増やすのを、何回目でやめるか。"""
    max_splats: PositiveInt


def _judge_by_rule(photos: TrainingPhotos) -> TrainingBudget:
    wanted = round(photos.photos * photos.uses_per_photo / ROUNDED_TO) * ROUNDED_TO
    steps = min(max(wanted, STEPS[0]), STEPS[-1])
    return TrainingBudget(
        steps=steps,
        growth_steps=steps // 2,
        max_splats=photos.max_splats,
        reason=(
            f"写真 {photos.photos} 枚を {photos.uses_per_photo} 回ずつ使う回数にし、"
            f"粒を増やすのは半分でやめる（回数は {STEPS[0]} から {STEPS[-1]} まで）"
        ),
    )


def _find_fault(photos: TrainingPhotos, answer: TrainingBudget) -> str | None:
    if answer.steps not in STEPS:
        return f"steps は {STEPS[0]} から {STEPS[-1]} までにしてください"
    if answer.growth_steps > answer.steps:
        return "growth_steps が steps を超えています"
    if answer.max_splats not in SPLATS:
        return f"max_splats は {SPLATS[0]} から {SPLATS[-1]} までにしてください"
    return None


def _ask(photos: TrainingPhotos) -> Question:
    return Question(
        "家の中を撮った写真から、3D Gaussian Splatting のモデルを学習します。1 回に写真を 1 枚"
        "使うので、写真が多いのに回数が少ないと、寄って撮った所がぼやけます。粒は、始めに"
        "どんどん増え、途中で増やすのをやめて、残りの回数で仕上げます。\n"
        "uses_per_photo は、写真 1 枚を何回使うとよいかの目安、max_splats は、粒の数の上限の目安"
        "です。メモリーが 8 GB の GPU では、300 万個まで学習できています。\n\n"
        f"{photos.model_dump_json(indent=1)}\n\n"
        "steps に学習の回数を、growth_steps に粒を増やすのをやめる回を、max_splats に粒の数の"
        f"上限を書いてください。steps は {STEPS[0]} から {STEPS[-1]} まで、max_splats は "
        f"{SPLATS[0]} から {SPLATS[-1]} までにしてください。\n"
        "reason には、そう決めた理由を 1、2 文で書いてください。"
    )


def _make_point(number: int) -> DecisionPoint:
    return DecisionPoint(
        name=f"training_budget_{number}",
        title=f"{number} 回目の学習を、何回行うか",
        answer_type=TrainingBudget,
        default_judge=Judge.RULE,
        rule=_judge_by_rule,
        question=_ask,
        find_fault=_find_fault,
    )


TRAINING_BUDGET_1 = _make_point(1)
TRAINING_BUDGET_2 = _make_point(2)
