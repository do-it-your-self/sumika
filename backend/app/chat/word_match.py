"""言葉の一致で、質問に近い文を探す。"""

import math
import unicodedata
from collections import Counter
from collections.abc import Iterable

# BM25 の、よく使われる値。同じ言葉が何度も出る文と、長い文を、どれだけ割り引くか
REPEAT_DISCOUNT = 1.2
LENGTH_DISCOUNT = 0.75


class WordMatcher:
    """日本語は言葉の切れ目が分からないので、2 文字ずつに区切り、BM25 で比べる。"""

    def __init__(self, texts: Iterable[str]) -> None:
        self._counts = [Counter(_pairs_of(text)) for text in texts]
        self._lengths = [count.total() for count in self._counts]
        self._appearances = Counter(pair for count in self._counts for pair in count)

    def closest(self, words: str, limit: int) -> list[int]:
        """近い順に、文の番号を返す。1 つも一致しない文は返さない。"""
        pairs = set(_pairs_of(words))
        scores = [self._score(index, pairs) for index in range(len(self._counts))]
        matched = [index for index, score in enumerate(scores) if score > 0]
        return sorted(matched, key=lambda index: -scores[index])[:limit]

    def _score(self, index: int, pairs: set[str]) -> float:
        count = self._counts[index]
        average = sum(self._lengths) / len(self._lengths)
        length = 1 - LENGTH_DISCOUNT + LENGTH_DISCOUNT * self._lengths[index] / max(average, 1)
        return sum(
            self._rarity(pair)
            * count[pair]
            * (REPEAT_DISCOUNT + 1)
            / (count[pair] + REPEAT_DISCOUNT * length)
            for pair in pairs
            if pair in count
        )

    def _rarity(self, pair: str) -> float:
        having = self._appearances[pair]
        return math.log(1 + (len(self._counts) - having + 0.5) / (having + 0.5))


def _pairs_of(text: str) -> list[str]:
    # 「ＬＤＫ」と「LDK」のような、全角と半角の違いを無くす
    normalized = unicodedata.normalize("NFKC", text).lower()
    letters = "".join(letter for letter in normalized if letter.isalnum())
    return [letters[start : start + 2] for start in range(len(letters) - 1)]
