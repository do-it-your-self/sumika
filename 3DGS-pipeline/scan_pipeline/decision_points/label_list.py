"""写真から探す物の名前を、その家に合わせて、どう足し引きするか。"""

from pathlib import Path

from pydantic import BaseModel, Field

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.images.contact_sheet import COLUMNS
from scan_processing.labels.catalog import NewLabel

MAX_LABELS = 120
"""写真 1 枚ごとに、名前の数だけ時間がかかる。"""


class LabelsToSearch(BaseModel, frozen=True):
    labels: list[NewLabel]
    """いま探すことになっている物。"""
    fixed: list[str]
    """labels のうち、外せない名前。"""
    never: list[NewLabel]
    """小さすぎるので探さない物。"""
    photos: list[str]
    """見本に並べた写真の名前。"""
    sheet: str
    """見本のファイル。"""
    folder: Path = Field(exclude=True)
    """見本のあるフォルダー。置き場所を移しても、前の答えを使えるように、材料には数えない。"""


class LabelChanges(Answer):
    add: list[NewLabel]
    """足す物。"""
    remove: list[str]
    """探さなくてよい物の名前。"""


def _judge_by_rule(searched: LabelsToSearch) -> LabelChanges:
    return LabelChanges(
        add=[], remove=[], reason=f"もとの一覧の {len(searched.labels)} 個のまま探す"
    )


def _find_fault(searched: LabelsToSearch, answer: LabelChanges) -> str | None:
    names = {label.name for label in searched.labels}
    for name in answer.remove:
        if name not in names:
            return f"remove の {name} は、探す物の名前にありません"
        if name in searched.fixed:
            return f"remove の {name} は、外せない名前です"
    never_names = {label.name for label in searched.never}
    never_prompts = {label.prompt for label in searched.never}
    for label in answer.add:
        if label.name in never_names or label.prompt in never_prompts:
            return f"add の {label.name} は、小さすぎるので探さない物です"
        if label.name in names:
            return f"add の {label.name} は、もうある名前です"
        names.add(label.name)
    count = len(names) - len({*answer.remove})
    if count > MAX_LABELS:
        return f"探す物が {count} 個になります。{MAX_LABELS} 個までにしてください"
    return None


def _ask(searched: LabelsToSearch) -> Question:
    material = searched.model_dump_json(indent=1, include={"labels", "fixed", "never"})
    return Question(
        f"画像は、1 軒の家の中と外を歩いて撮った写真 {len(searched.photos)} 枚を、撮った順に"
        f"左上から右へ {COLUMNS} 枚ずつ並べたものです。この家の写真の全部から、名前を付けた物を、"
        "画像の切り抜きのモデルで探します。labels は、いま探すことになっている物です。name は一意の"
        "名前、ja は画面に出す日本語の名前、prompt はモデルに渡す英語の言葉、kind は、壁や床の"
        "ように家の外側をつくる面なら surface、それ以外は object です。\n\n"
        f"{material}\n\n"
        "この家に合わせて、一覧を直してください。\n"
        "- 写真に写っているのに一覧に無い、椅子くらいより大きい物を add に足します。name は英語の"
        "小文字と数字と _ で、prompt はその物だけを指す短い英語にします。\n"
        "- never にある物と、それくらい小さい物は足しません。building や furniture のように、"
        "いくつもの物を指す言葉も使いません。\n"
        "- この家に無いと言い切れる物だけを remove に書きます。見本に写っていないだけの物は、"
        "残しておきます。fixed にある名前は外せません。\n"
        f"- 全部で {MAX_LABELS} 個までにします。直す所が無ければ、add も remove も空にします。\n"
        "reason には、足した物と外した物の理由を、1、2 文で書いてください。",
        images=(searched.folder / searched.sheet,),
    )


LABEL_LIST = DecisionPoint(
    name="label_list",
    title="写真から探す物の名前を、どう足し引きするか",
    answer_type=LabelChanges,
    default_judge=Judge.CLAUDE,
    rule=_judge_by_rule,
    question=_ask,
    find_fault=_find_fault,
)
