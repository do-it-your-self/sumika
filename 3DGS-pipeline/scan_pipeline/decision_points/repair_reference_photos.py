"""撮影位置を直すとき、基準の写真のどれを、動画のどの写真と見比べるか。"""

from math import ceil

from pydantic import BaseModel, ConfigDict, NonNegativeInt, PositiveInt

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question

# 上限は目安なので、これだけ超えても断らない
SPARE = 1.05


class UncheckedStretch(BaseModel, frozen=True):
    """正しい場所にあると確かめられていない、動画のひと続き。"""

    start_s: float
    end_s: float
    photos: int
    """動画の写真の枚数。"""
    seen_in: list[int]
    """同じ場所を写していると分かっている、基準の写真の番号。"""


class UncheckedWalk(BaseModel, frozen=True):
    stretches: list[UncheckedStretch]
    reference_photos: int
    """基準の写真の枚数。番号は、撮った順に 0 から付ける。"""
    reference_every: int
    margin: int
    """seen_in の前後何枚までを、同じ場所を写した写真と見なすか。"""
    max_pairs: int


class Search(BaseModel):
    """動画のひと続きと、基準の写真のひと続きを、総当たりで見比べる。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stretch: NonNegativeInt
    """stretches の何番目か。"""
    first: NonNegativeInt
    last: NonNegativeInt
    """基準の写真の番号の範囲。"""
    reference_every: PositiveInt
    """基準の写真の何枚ごとに、一番くっきりした 1 枚を使うか。"""
    photo_every: PositiveInt
    """動画の写真の何枚ごとに 1 枚を使うか。"""


class ReferenceSearches(Answer):
    searches: list[Search]


def _count_pairs(walk: UncheckedWalk, search: Search) -> int:
    references = ceil((search.last - search.first + 1) / search.reference_every)
    return references * ceil(walk.stretches[search.stretch].photos / search.photo_every)


def _judge_by_rule(walk: UncheckedWalk) -> ReferenceSearches:
    searches = []
    for number, stretch in enumerate(walk.stretches):
        first, last = 0, walk.reference_photos - 1
        if stretch.seen_in:
            first = max(first, min(stretch.seen_in) - walk.margin)
            last = min(last, max(stretch.seen_in) + walk.margin)
        search = Search(
            stretch=number,
            first=first,
            last=last,
            reference_every=walk.reference_every,
            photo_every=1,
        )
        searches.append(search)

    def total() -> int:
        return sum(_count_pairs(walk, search) for search in searches)

    while total() > walk.max_pairs:
        largest = max(range(len(searches)), key=lambda i: _count_pairs(walk, searches[i]))
        search = searches[largest]
        if search.photo_every >= walk.stretches[search.stretch].photos:
            break
        searches[largest] = search.model_copy(update={"photo_every": search.photo_every + 1})
    reason = (
        f"確かめられていない {len(searches)} か所を、同じ場所を写した基準の写真の前後 "
        f"{walk.margin} 枚までと見比べる（どれが写しているか分からない所は、全部と見比べる）。"
        f"見比べるのは {total()} 組"
    )
    if any(search.photo_every > 1 for search in searches):
        reason += f"（{walk.max_pairs} 組を超えないように、動画の写真を間引いた）"
    return ReferenceSearches(searches=searches, reason=reason)


def _find_fault(walk: UncheckedWalk, answer: ReferenceSearches) -> str | None:
    for search in answer.searches:
        if search.stretch >= len(walk.stretches):
            return f"stretch の {search.stretch} は、確かめられていない所の番号にありません"
        if not search.first <= search.last < walk.reference_photos:
            return (
                f"first の {search.first} と last の {search.last} が、"
                f"0 から {walk.reference_photos - 1} までの範囲になっていません"
            )
    missing = set(range(len(walk.stretches))) - {search.stretch for search in answer.searches}
    if missing:
        return f"stretch の {min(missing)} を見比べる基準の写真がありません"
    pairs = sum(_count_pairs(walk, search) for search in answer.searches)
    if pairs > SPARE * walk.max_pairs:
        return f"見比べる組が {pairs} 組になり、上限の {walk.max_pairs} 組を超えます"
    return None


def _ask(walk: UncheckedWalk) -> Question:
    return Question(
        "家の中を歩いて撮った動画の写真から撮影位置を計算しましたが、道筋の一部が、間違った場所に"
        "置かれています。直すために、位置の分かっている基準の写真を、動画の写真と見比べて増やします。\n"
        "stretches は、正しい場所にあると確かめられていない、動画のひと続きです。seen_in は、"
        "そこと同じ場所を写していると分かっている、基準の写真の番号です。番号は撮った順なので、"
        "番号の近い写真は、近い場所を写しています。seen_in が空のときは、どの写真が同じ場所を"
        "写しているか分かりません。\n\n"
        f"{walk.model_dump_json(indent=1)}\n\n"
        "stretches のそれぞれについて、見比べる基準の写真の範囲を 1 つ以上決めてください。"
        "stretch は stretches の番号（0 から）、first と last は基準の写真の番号の範囲、"
        "reference_every と photo_every は、基準の写真と動画の写真を、何枚ごとに 1 枚使うかです。\n"
        "ひと続きは、あとで短い区間に分かれることがあり、区間ごとに 3 枚以上の基準の写真が"
        "要ります。見比べる組（使う基準の写真の枚数 × 使う動画の写真の枚数）は、全部で max_pairs "
        "までにしてください。材料の reference_every と margin は、規則で決めるときに使う値で、"
        "参考です。\n"
        "reason には、そう決めた理由を 1、2 文で書いてください。"
    )


REPAIR_REFERENCE_PHOTOS = DecisionPoint(
    name="repair_reference_photos",
    title="直すとき、どの基準の写真を足すか",
    answer_type=ReferenceSearches,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
    find_fault=_find_fault,
)
