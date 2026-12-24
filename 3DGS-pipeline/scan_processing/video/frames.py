"""動画にどんなフレームが入っているかを、復号する前に調べる。"""

import json
import mmap
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from scan_processing.errors import ProcessingError
from scan_processing.programs import read_output

# 記録に失敗した所は、0xFF で埋まる。ふつうの映像のデータでは、ここまで長く続かない
FILLED = b"\xff" * 4096
# 明るさの表し方のうち、HDR に使う HLG と PQ
HDR_TRANSFERS = {"arib-std-b67", "smpte2084"}
# 映像の長さの書き方には、これくらいまでの食い違いがある
LENGTH_TOLERANCE_S = 1.0


@dataclass(frozen=True)
class Packet:
    """1 フレーム分のデータ。"""

    pts: int
    time_s: float
    start: int
    size: int
    is_key: bool
    is_shown: bool


@dataclass(frozen=True)
class Frame:
    number: int
    """表示の順の番号。0 から始まる。"""
    pts: int
    """表示する時刻。動画の中の単位による整数なので、フレームを取り違えずに指せる。"""
    time_s: float
    usable: bool
    """壊れたデータを使わずに、復号できるか。"""


def list_frames(ffprobe: str, video: Path) -> list[Frame]:
    packets = _read_packets(ffprobe, video)
    usable = find_usable(packets, find_filled_ranges(video))
    shown = [packet for packet in packets if packet.is_shown]
    shown.sort(key=lambda packet: packet.pts)
    return [
        Frame(number, packet.pts, packet.time_s, packet.pts in usable)
        for number, packet in enumerate(shown)
    ]


def _read_packets(ffprobe: str, video: Path) -> list[Packet]:
    """復号の順に返す。正しい写真を取り出せない動画は、理由を付けて断る。"""
    entries = "stream=color_transfer,duration:packet=pts,pts_time,duration_time,pos,size,flags"
    output = read_output(
        [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", entries]
        + ["-of", "json=compact=1", video]
    )
    found = json.loads(output)
    packets = found["packets"]
    if not packets:
        raise ProcessingError(f"{video.name} に映像が入っていません")
    [stream] = found["streams"]
    if stream.get("color_transfer") in HDR_TRANSFERS:
        raise ProcessingError(
            f"{video.name} は HDR の動画なので、写真の色が変わってしまいます。"
            "HDR を切って撮るか、SDR に変換した動画を使ってください"
        )
    if any("pts" not in packet for packet in packets):
        raise ProcessingError(
            f"{video.name} には、フレームを表示する時刻が入っていません。"
            "MP4 か MOV の動画を使ってください"
        )
    _require_whole_video(video, float(stream.get("duration", 0)), packets)
    return [
        Packet(
            pts=packet["pts"],
            time_s=float(packet["pts_time"]),
            start=int(packet["pos"]),
            size=int(packet["size"]),
            is_key="K" in packet["flags"],
            is_shown="D" not in packet["flags"],
        )
        for packet in packets
    ]


def _require_whole_video(video: Path, length_s: float, packets: Sequence[dict[str, str]]) -> None:
    """途中で切れた動画でも、長さの書いてある所が残っていれば、ffprobe は成功する。

    フレームの数では見分けられない。編集で終わりを隠した動画も、読める数が書いてある数より少ない。
    """
    # 始まりが 0 秒でない動画も、最後のフレームが何秒も続く動画もある
    start_s = min(float(packet["pts_time"]) for packet in packets)
    end_s = max(
        float(packet["pts_time"]) + float(packet.get("duration_time", 0)) for packet in packets
    )
    if end_s - start_s < length_s - LENGTH_TOLERANCE_S:
        raise ProcessingError(
            f"{video.name} は {length_s:.0f} 秒の動画ですが、"
            f"{end_s - start_s:.0f} 秒分しか入っていません。"
            "コピーや変換が途中で止まっていないかを確かめてください"
        )


def find_filled_ranges(video: Path) -> list[range]:
    """0xFF で埋まっている範囲を、ファイルの先頭からの位置で返す。"""
    ranges = []
    with video.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        start = data.find(FILLED)
        while start >= 0:
            end = start + len(FILLED)
            while data[end : end + len(FILLED)] == FILLED:
                end += len(FILLED)
            while data[end : end + 1] == b"\xff":
                end += 1
            ranges.append(range(start, end))
            start = data.find(FILLED, end)
    return ranges


def find_usable(packets: Sequence[Packet], filled: Sequence[range]) -> set[int]:
    """壊れたデータを使わずに復号できるフレームの pts を返す。

    フレームは、直前のキーフレームからそこまでのデータを順に使って復号する。
    途中に壊れたデータがあると、次のキーフレームまで画面が崩れる。
    """
    usable = set()
    previous_group_ok = False
    group_ok = False
    key_pts = 0
    for packet in packets:
        if packet.is_key:
            previous_group_ok = group_ok
            group_ok = True
            key_pts = packet.pts
        group_ok = group_ok and not _overlaps(packet, filled)
        # キーフレームより先に表示するフレームは、1 つ前のまとまりのデータも使う
        needs_previous_group = packet.pts < key_pts
        if group_ok and (previous_group_ok or not needs_previous_group):
            usable.add(packet.pts)
    return usable


def _overlaps(packet: Packet, filled: Sequence[range]) -> bool:
    last_byte = packet.start + packet.size - 1
    index = bisect_right(filled, last_byte, key=lambda span: span.start) - 1
    return index >= 0 and filled[index].stop > packet.start
