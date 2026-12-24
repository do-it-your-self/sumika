"""画像ごとに、枠と点で指した物 1 つを SAM 3 で切り抜く。切り抜き用の環境の Python で動く。

使い方: python -m scan_processing.gpu_programs.segment_boxes <重みのフォルダー> <依頼の .json>
1 画素を 1 バイトにして（切り抜いた所は 1、ほかは 0）、画像の順に、標準出力へ続けて書く。
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image
from transformers import Sam3TrackerModel, Sam3TrackerProcessor

from scan_processing.gpu_programs.picture_output import take_standard_output

PRECISION = torch.bfloat16
INSIDE, OUTSIDE = 1, 0
"""点の印。物の中の点と、外の点。"""


def main() -> None:
    weights, request_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    with take_standard_output() as output:
        processor = Sam3TrackerProcessor.from_pretrained(weights)
        model = Sam3TrackerModel.from_pretrained(weights, dtype=PRECISION).to("cuda").eval()
        for target in request:
            output.write(_segment(processor, model, target).tobytes())
            output.flush()


@torch.inference_mode()
def _segment(
    processor: Sam3TrackerProcessor, model: Sam3TrackerModel, target: dict[str, Any]
) -> np.ndarray:
    with Image.open(target["picture"]) as file:
        picture = file.convert("RGB")
    prompts = {"input_boxes": [[target["box"]]]}
    points = target["include"] + target["exclude"]
    if points:
        marks = [INSIDE] * len(target["include"]) + [OUTSIDE] * len(target["exclude"])
        prompts |= {"input_points": [[points]], "input_labels": [[marks]]}
    inputs = processor(images=picture, return_tensors="pt", **prompts).to("cuda")
    inputs["pixel_values"] = inputs["pixel_values"].to(PRECISION)
    outputs = model(**inputs, multimask_output=False)
    [masks] = processor.post_process_masks(
        outputs.pred_masks.float().cpu(), inputs["original_sizes"].cpu()
    )
    return masks[0, 0].bool().numpy().astype(np.uint8)


if __name__ == "__main__":
    main()
