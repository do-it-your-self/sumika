"""写真に写った物を、名前ごとに SAM 3 で切り抜く。切り抜き用の環境の Python で動く。

使い方: python -m scan_processing.gpu_programs.segment_photos <重みのフォルダー> <依頼の .json>
1 画素を名前の番号の 1 バイトにして、写真の順に、標準出力へ続けて書く。
"""

import json
import sys
from collections.abc import Iterator
from itertools import batched
from pathlib import Path
from typing import Any

import torch
from PIL import Image
from transformers import Sam3Model, Sam3Processor

from scan_processing.gpu_programs.picture_output import take_standard_output
from scan_processing.labels.painting import Mask, paint_masks

# 一度に聞く名前の数。増やすと速いが、8 GB の GPU ではメモリーが足りなくなる
LABELS_AT_ONCE = 8
MASK_THRESHOLD = 0.5
PRECISION = torch.bfloat16


def main() -> None:
    weights, request_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    with take_standard_output() as output:
        segmenter = Segmenter(weights, request["labels"], request["threshold"])
        for path in request["photos"]:
            with Image.open(path) as photo:
                picture = photo.convert("RGB")
            masks = segmenter.find(picture)
            output.write(paint_masks(masks, (picture.height, picture.width)).tobytes())
            output.flush()


class Segmenter:
    def __init__(self, weights: Path, labels: list[dict[str, Any]], threshold: float):
        self._threshold = threshold
        self._processor = Sam3Processor.from_pretrained(weights)
        self._model = Sam3Model.from_pretrained(weights, dtype=PRECISION).to("cuda").eval()
        # 名前の言葉は、どの写真でも同じなので、始めに一度だけ計算する
        self._batches = []
        for batch in batched(labels, LABELS_AT_ONCE):
            words = self._processor(
                text=[label["prompt"] for label in batch], return_tensors="pt", padding=True
            ).to("cuda")
            self._batches.append((batch, words))

    @torch.inference_mode()
    def find(self, picture: Image.Image) -> list[Mask]:
        pixels = self._processor(images=picture, return_tensors="pt").pixel_values
        features = self._model.get_vision_features(pixel_values=pixels.to("cuda", PRECISION))
        masks = []
        for batch, words in self._batches:
            outputs = self._model(
                vision_embeds=_repeat(features, len(batch)),
                input_ids=words.input_ids,
                attention_mask=words.attention_mask,
            )
            found = self._processor.post_process_instance_segmentation(
                outputs,
                threshold=self._threshold,
                mask_threshold=MASK_THRESHOLD,
                target_sizes=[(picture.height, picture.width)] * len(batch),
            )
            for label, instances in zip(batch, found, strict=True):
                masks.extend(_read_masks(label, instances))
        # 切り抜きの数は写真ごとに違うので、確保したままだと、写真を重ねるごとに GPU のメモリーが
        # 減っていき、足りなくなると PC のメモリーを使って遅くなる
        torch.cuda.empty_cache()
        return masks


def _repeat(features: Any, count: int) -> Any:
    """1 枚の写真の特徴を、count 個の名前で使い回せる形にする。"""
    repeated = {}
    for name, value in features.items():
        if isinstance(value, torch.Tensor):
            repeated[name] = value.expand(count, *value.shape[1:])
        else:
            repeated[name] = tuple(part.expand(count, *part.shape[1:]) for part in value)
    return type(features)(**repeated)


def _read_masks(label: dict[str, Any], instances: dict[str, torch.Tensor]) -> Iterator[Mask]:
    scores = instances["scores"].float().tolist()
    for pixels, score in zip(instances["masks"].bool().cpu().numpy(), scores, strict=True):
        yield Mask(label["id"], label["is_surface"], score, pixels)


if __name__ == "__main__":
    main()
