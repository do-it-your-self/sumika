"""Brush で、写真から Splat を学習する。

何時間もかかるので、途中の Splat をときどき書き出しておき、止まったあとはそこから続ける。
"""

import os
import shutil
from dataclasses import astuple, dataclass
from pathlib import Path

from scan_processing.errors import ProcessingError
from scan_processing.programs import run_program
from scan_processing.splats.ply import count_splats, is_whole

SPLAT = "splat.ply"
UNFINISHED = "unfinished"
EXPORTS = 10
# 粒を足したり消したりする計算を、何回ごとに行うか。Brush の標準の値
REFINE_EVERY = 200
# 回数とともに、始めの値から終わりの値まで、同じ割合ずつ下げる値。Brush の標準の値
FALLING_RATES = {"lr-mean": (2e-5, 1e-6), "lr-scale": (1e-2, 6e-3)}


@dataclass(frozen=True, kw_only=True)
class TrainingPlan:
    steps: int
    """学習の回数。1 回に、写真を 1 枚使う。"""
    growth_steps: int
    """粒を増やすのを、何回目でやめるか。"""
    max_splats: int
    sh_degree: int
    """見る向きによる色の変わり方を、どれだけ細かく表すか。"""


def train_splat(brush: str, photo_set: Path, plan: TrainingPlan, output: Path) -> int:
    """output に SPLAT を書き、粒の数を返す。

    同じ計画で途中まで学習した結果が output に残っていれば、そこから続ける。
    """
    unfinished = output / UNFINISHED / "_".join(map(str, astuple(plan)))
    unfinished.mkdir(parents=True, exist_ok=True)
    done, splat = _find_last_export(unfinished)
    if done < plan.steps:
        photos = photo_set
        if splat is not None:
            photos = _add_start(photo_set, splat, unfinished / "photos")
        _run_brush(brush, photos, plan, done, unfinished)
        done, splat = _find_last_export(unfinished)
    if done < plan.steps:
        # Brush は、ファイルを書けなくても成功として終わる
        raise ProcessingError(
            f"学習の結果を書けませんでした（{plan.steps} 回のうち {done} 回目までは残っています）。"
            "ディスクの空きを確かめて、もう一度流してください"
        )
    splat.replace(output / SPLAT)
    shutil.rmtree(output / UNFINISHED)
    return count_splats(output / SPLAT)


def _find_last_export(folder: Path) -> tuple[int, Path | None]:
    """最後に書き出した Splat と、それが何回目か。書いている途中で切れたものは使わない。"""
    exports = [(int(path.stem), path) for path in folder.glob("*.ply") if is_whole(path)]
    return max(exports, default=(0, None))


def _add_start(photo_set: Path, splat: Path, output: Path) -> Path:
    """写真の一式に、始めの Splat を加えたフォルダーを作る。ファイルは写さずに、同じものを指す。"""
    shutil.rmtree(output, ignore_errors=True)
    shutil.copytree(photo_set, output, copy_function=os.link)
    os.link(splat, output / "init.ply")
    return output


def _run_brush(brush: str, photos: Path, plan: TrainingPlan, done: int, folder: Path) -> None:
    options = {
        "start-iter": done,
        "total-steps": plan.steps,
        "growth-stop-iter": plan.growth_steps,
        "refine-every": REFINE_EVERY,
        "max-splats": plan.max_splats,
        "sh-degree": plan.sh_degree,
        # 粒を足した直後に書き出すと、続けるときに、次に足す粒を選ぶ材料がそろう
        "export-every": max(plan.steps // EXPORTS // REFINE_EVERY, 1) * REFINE_EVERY + 1,
        "export-path": folder,
        "export-name": "{iter}.ply",
    }
    for name, (first, last) in FALLING_RATES.items():
        # Brush は、続きからでも始めの値に戻すので、そこまでに下がった値を渡す
        fallen = (last / first) ** (done / plan.steps)
        options |= {name: first * fallen, f"{name}-end": last * fallen}
    arguments = [f"--{name}={value}" for name, value in options.items()]
    # Brush は、作業用のファイルを動かした場所に書く。経過は、この変数があるときだけ書く
    run_program(
        [brush, photos, *arguments], cwd=folder, variables={"RUST_LOG": "warn,brush_cli=info"}
    )
