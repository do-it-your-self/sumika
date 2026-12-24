"""人がブラウザーのページで決めた答えの、置き場所。

設定のファイルの [answers.<判断>] に書くのと同じものを、JSON で置く。
"""

import json
from pathlib import Path
from typing import Any

from scan_pipeline.errors import PipelineError

REVIEW = "review"
"""ページと答えを置く、version の下のフォルダー。"""


def save_answer(version: Path, point_name: str, answer: dict[str, Any]) -> None:
    path = _find(version, point_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    # 書いている途中で止まっても、前の答えを壊さない
    unfinished = path.with_suffix(".part")
    unfinished.write_text(json.dumps(answer, ensure_ascii=False, indent=1), encoding="utf-8")
    unfinished.replace(path)


def read_answer(version: Path, point_name: str) -> dict[str, Any] | None:
    path = _find(version, point_name)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise PipelineError(
            f"{path} を読めません。消してから、答え直してください: {error}"
        ) from error


def _find(version: Path, point_name: str) -> Path:
    return version / REVIEW / f"{point_name}.json"
