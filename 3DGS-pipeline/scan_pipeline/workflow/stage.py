"""工程 1 つの形と、流すときに渡すもの。"""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from scan_pipeline.decisions.desk import DecisionDesk
from scan_pipeline.decisions.point import DecisionPoint
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.locations import FolderName, ScanFolders, ScanInputs


class StageParams(BaseModel):
    """工程の設定値。工程ごとに、標準の値を付けた項目を足す。"""

    model_config = ConfigDict(extra="forbid", frozen=True)


@dataclass(frozen=True)
class StageWork[P: StageParams]:
    """工程を流すときに渡すもの。"""

    params: P
    folders: ScanFolders
    inputs: ScanInputs
    tools: InstalledTools
    desk: DecisionDesk
    remakes: bool
    """設定が前と同じまま、流し直すように言われたか。取っておいた結果も、使わずに作り直す。"""


def always(_work: StageWork) -> bool:
    """いつも GPU を使う工程の uses_gpu に付ける。"""
    return True


@dataclass(frozen=True, kw_only=True)
class Stage[P: StageParams]:
    name: str
    title: str
    folder: FolderName
    """結果と記録を置くフォルダー。"""
    outputs: tuple[str, ...]
    """folder の下にできるもの。1 つでも無くなっていれば流し直す。前の結果は、流す前に消える。"""
    run: Callable[[StageWork[P]], str]
    """計算して結果を書き、結果のまとめを 1 行で返す。"""
    params_type: type[P]
    tools: tuple[str, ...] = ()
    """InstalledTools のうち、使うもの。"""
    inputs: tuple[str, ...] = ()
    """設定の [inputs] のうち、使うもの。"""
    check_inputs: Callable[[ScanInputs, P], None] | None = None
    """使えない入力か設定値を、直し方を書いて断る。何かを流し始める前にも呼ぶ。"""
    decisions: tuple[DecisionPoint, ...] = ()
    if_program_fails: str = ""
    """外部のソフトが失敗したときに、使う人に確かめてもらうこと。"""
    uses_gpu: Callable[[StageWork[P]], bool] | None = None
    """GPU を使う工程に付ける。True を返したときは、この PC で同時に 1 つだけ流す。

    設定や前の工程の結果しだいで、GPU を使わずに済むことがある。
    """
    resumable: bool = False
    """途中で止まったあと、設定が同じなら、結果を消さずに流す。run は、できている分を飛ばす。"""
