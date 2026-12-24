"""Splat から描いた画面の崩れを、NVIDIA Fixer で直す。

写真から離れた位置の画面は、粒が浮いたり、ぼやけたりする。Fixer は、崩れた画面から、
崩れていない画面を推測する。
"""

from dataclasses import dataclass
from pathlib import Path

from scan_processing.errors import ProcessingError
from scan_processing.programs import run_program

CONTAINER = "sumika-fixer"
PICTURE_SIZE = (1024, 576)
"""Fixer が扱う画像の幅と高さ。"""


@dataclass(frozen=True)
class Fixer:
    docker: str
    image: str
    weights: Path


def restore_pictures(fixer: Fixer, pictures: Path, output: Path) -> None:
    """pictures の画像を直して、同じ名前と同じ形式で output に書く。"""
    output.mkdir()
    remove = [fixer.docker, "rm", "--force", CONTAINER]
    command = [fixer.docker, "run", "--rm", "--name", CONTAINER, "--gpus", "all"]
    command += ["--network", "none", "--shm-size", "2g"]
    command += ["--volume", f"{fixer.weights}:/work/models:ro"]
    command += ["--volume", f"{pictures}:/work/input:ro", "--volume", f"{output}:/work/output"]
    command += [fixer.image, "python", "src/inference_pretrained_model.py"]
    command += ["--model", "models/pretrained/pretrained_fixer.pkl"]
    # timestep は直す強さ。Fixer を作った人たちが勧めている値
    command += ["--input", "input", "--output", "output", "--timestep", "250"]
    command += ["--batch_size", "1", "--warmup-iters", "0"]
    # docker のコマンドが止まっても、コンテナは GPU を使ったまま動き続ける
    run_program(remove)
    try:
        run_program(command)
    finally:
        run_program(remove)
    # 成功として終わっても、全部の画面が書き出されたとは限らない
    names = {path.name for path in pictures.iterdir()}
    missing = sorted(names - {path.name for path in output.iterdir()})
    if missing:
        raise ProcessingError(
            f"{len(names)} 枚の画面のうち {len(missing)} 枚が、直されずに終わりました"
            f"（{missing[0]} など）"
        )
