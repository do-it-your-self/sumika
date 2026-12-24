"""工程、判断、API の呼び出しの記録。

結果を置くフォルダーごとの records/ に、1 件を 1 行の JSON で書き足す。
フォルダーをほかのスキャンと共有しても、どの工程が済んでいるかが分かる。
"""

import json
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from scan_pipeline.errors import PipelineError, describe_invalid


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RunStatus(StrEnum):
    QUEUED = "queued"
    """GPU の順番を待っている。前の結果には、まだ触っていない。"""
    RUNNING = "running"
    DONE = "done"
    STOPPED = "stopped"
    """人の答えや確認を待っている。"""
    FAILED = "failed"


class Accepted(Record):
    """済んだあとで変わったものがあっても、結果を作り直さずに使うと、人が認めた記録。"""

    scan: str
    """どのスキャンのために認めたか。フォルダーを共有する、ほかのスキャンでは使わない。"""
    params: dict[str, Any]
    """認めたときの設定値。"""
    based_on: str | None
    """認めたときの、1 つ前の工程を流した記録の id。"""
    accepted_at: datetime


class StageRun(Record):
    """工程を 1 回流した記録。何かが変わるたびに、同じ id で 1 行書く。最後の行が今の状態。"""

    id: str
    stage: str
    scan: str | None = None
    """どのスキャンを流したときの記録か。これを書いていなかったバージョンの記録では、None。"""
    status: RunStatus
    params: dict[str, Any]
    """流したときの設定値。"""
    based_on: str | None
    """1 つ前の工程を流した記録の id。前の工程が流し直されたことに、これで気づく。"""
    cleared: bool = False
    """前の結果を消し終えたか。その前に止まったときは、前の結果が一部残っているかもしれない。"""
    message: str | None = None
    """結果のまとめか、止まった理由。"""
    started_at: datetime
    finished_at: datetime | None = None
    accepted: tuple[Accepted, ...] = ()
    """作ったときと違っても、この結果を使ってよいと、人が認めたもの。"""

    @field_validator("params")
    @classmethod
    def _use_the_present_name(cls, params: dict[str, Any]) -> dict[str, Any]:
        """入力の中身を、別の名前で書いていたバージョンの記録も、今の設定と比べられるようにする。"""
        params = dict(params)
        if "input_bytes" in params:
            params["input_contents"] = params.pop("input_bytes")
        return params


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


def read_runs(folder: Path, stage: str) -> list[StageRun]:
    """1 つの工程の記録を、書いた順に返す。始めずに終わったものは除く。"""
    return [
        run
        for run in stage_runs(folder).read()
        if run.stage == stage and run.status is not RunStatus.QUEUED
    ]


def find_queued(folder: Path, stage: str) -> StageRun | None:
    """工程が GPU の順番を待っていれば、その記録を返す。止められたものは返さない。"""
    for run in stage_runs(folder).read()[-1:]:
        if run.stage == stage and run.status is RunStatus.QUEUED and run.finished_at is None:
            return run
    return None


def decisions(folder: Path) -> RecordFile[Decision]:
    return RecordFile(folder / "records" / "decisions.jsonl", Decision)


def api_calls(folder: Path) -> RecordFile[ApiCall]:
    return RecordFile(folder / "records" / "api_calls.jsonl", ApiCall)
