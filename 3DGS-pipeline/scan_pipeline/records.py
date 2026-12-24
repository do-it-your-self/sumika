"""工程、判断、API の呼び出しの記録。

結果を置くフォルダーごとの records/ に、1 件を 1 行の JSON で書き足す。
フォルダーをほかのスキャンと共有しても、どの工程が済んでいるかが分かる。
"""

import json
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from scan_pipeline.errors import PipelineError, describe_invalid


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RunStatus(StrEnum):
    RUNNING = "running"
    DONE = "done"
    STOPPED = "stopped"
    """人の答えや確認を待っている。"""
    FAILED = "failed"


class StageRun(Record):
    """工程を 1 回流した記録。始めたときと終わったときに、同じ id で 1 行ずつ書く。"""

    id: str
    stage: str
    status: RunStatus
    params: dict[str, Any]
    """流したときの設定値。"""
    based_on: str | None
    """1 つ前の工程を流した記録の id。前の工程が流し直されたことに、これで気づく。"""
    message: str | None = None
    """結果のまとめか、止まった理由。"""
    started_at: datetime
    finished_at: datetime | None = None


class Decision(Record):
    """判断 1 つ分の答え。"""

    stage_run_id: str
    point: str
    subject: str
    """何についての判断か。スキャン全体か、物や写真の 1 つ。"""
    judge: str
    answer: dict[str, Any]
    reason: str
    context: dict[str, Any]
    """判断の材料。"""
    context_digest: str
    """材料と聞き方の要約。同じなら、同じことを聞いている。"""
    fell_back: str | None = None
    """Claude の答えを使えず、規則で決めたときの原因。"""
    api_call_id: str | None = None
    """Claude に聞いた記録の id。前と同じことを聞いたときは、前の答えの id。"""
    meta: dict[str, Any] | None = None
    created_at: datetime


class ApiCall(Record):
    """Claude に 1 回聞いた記録。"""

    id: str
    stage_run_id: str
    label: str
    model: str
    request_id: str | None
    input_tokens: int
    output_tokens: int
    usd: float
    stop_reason: str | None
    created_at: datetime


class RecordFile[R: Record]:
    def __init__(self, path: Path, record_type: type[R]):
        self._path = path
        self._record_type = record_type

    def append(self, record: R) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        complete_size = sum(map(len, self._read_complete_lines()))
        with self._path.open("ab") as file:
            # 欠けた行を残して書くと、新しい行もつながって読めなくなる
            file.truncate(complete_size)
            file.write(record.model_dump_json().encode() + b"\n")

    def read(self) -> list[R]:
        records = []
        for number, line in enumerate(self._read_complete_lines(), start=1):
            try:
                records.append(self._record_type.model_validate_json(line))
            except ValidationError as error:
                raise PipelineError(
                    f"{self._path} の {number} 行目を読めません\n{describe_invalid(error)}"
                ) from error
        return records

    def _read_complete_lines(self) -> list[bytes]:
        """書いている途中で電源が落ちると、最後の行が欠ける。その行は、無かったものとする。"""
        if not self._path.exists():
            return []
        lines = self._path.read_bytes().splitlines(keepends=True)
        if lines and not _is_complete(lines[-1]):
            lines.pop()
        return lines


def _is_complete(line: bytes) -> bool:
    try:
        json.loads(line)
    except ValueError:
        return False
    return line.endswith(b"\n")


def stage_runs(folder: Path) -> RecordFile[StageRun]:
    return RecordFile(folder / "records" / "stage_runs.jsonl", StageRun)


def decisions(folder: Path) -> RecordFile[Decision]:
    return RecordFile(folder / "records" / "decisions.jsonl", Decision)


def api_calls(folder: Path) -> RecordFile[ApiCall]:
    return RecordFile(folder / "records" / "api_calls.jsonl", ApiCall)
