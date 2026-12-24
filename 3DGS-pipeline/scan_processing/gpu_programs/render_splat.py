"""Splat を、渡された視点から 1 枚ずつ描く。描画用の環境の Python で動く。

使い方: python -m scan_processing.gpu_programs.render_splat <Splat の .ply> <視点の .npz>
1 画素を赤・緑・青の 3 バイトにして、視点の順に、標準出力へ続けて書く。
"""

import os
import sys
from pathlib import Path
from typing import BinaryIO

import numpy as np
import torch
from gsplat.rendering import rasterization

from scan_processing.splats.ply import read_splats

# カメラに重なった粒は、画面を覆うので描かない
NEAREST_M = 0.05


def main() -> None:
    splat_path, views_path = map(Path, sys.argv[1:])
    with _take_standard_output() as output:
        splat = _load(splat_path)
        views = np.load(views_path)
        for world_to_camera, lens, size in zip(
            views["world_to_camera"], views["lens"], views["size"], strict=True
        ):
            output.write(_draw(splat, world_to_camera, lens, *size.tolist()))


def _take_standard_output() -> BinaryIO:
    """描画のライブラリーが画面に出す文が画像に混ざらないように、そちらは標準エラーに向ける。"""
    output = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    return output


def _load(path: Path) -> dict[str, torch.Tensor]:
    splats = read_splats(path)

    def pick(names: list[str]) -> torch.Tensor:
        return torch.from_numpy(np.stack([splats[name] for name in names], axis=1)).cuda()

    # 色は、赤の値が全部並んだあとに、緑、青と続く
    base = pick([f"f_dc_{color}" for color in range(3)])[:, :, None]
    count = sum(name.startswith("f_rest_") for name in splats.dtype.names)
    colors = [base]
    if count > 0:
        rest = pick([f"f_rest_{number}" for number in range(count)])
        colors.append(rest.reshape(len(splats), 3, -1))
    return {
        "means": pick(["x", "y", "z"]),
        "quats": pick([f"rot_{number}" for number in range(4)]),
        "scales": torch.exp(pick([f"scale_{number}" for number in range(3)])),
        "opacities": torch.sigmoid(pick(["opacity"])[:, 0]),
        "colors": torch.cat(colors, dim=2).transpose(1, 2),
    }


@torch.no_grad()
def _draw(
    splat: dict[str, torch.Tensor],
    world_to_camera: np.ndarray,
    lens: np.ndarray,
    width: int,
    height: int,
) -> bytes:
    view = torch.eye(4, device="cuda")
    view[:3] = torch.from_numpy(world_to_camera)
    camera = torch.from_numpy(lens).float().cuda()
    coefficients = splat["colors"].shape[1]
    pictures, _, _ = rasterization(
        **splat,
        viewmats=view[None],
        Ks=camera[None],
        width=width,
        height=height,
        near_plane=NEAREST_M,
        sh_degree=round(coefficients**0.5) - 1,
    )
    return (pictures[0].clamp(0, 1) * 255).round().byte().cpu().numpy().tobytes()


if __name__ == "__main__":
    main()
