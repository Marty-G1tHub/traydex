# -*- coding: utf-8 -*-
"""尖顶六边形。纸色填，墨色描边。标记是托盘上的一枚方块。各档单独画。"""
from __future__ import annotations

import math
import struct
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "tray.ico"
SIZES = (256, 128, 64, 60, 48, 40, 36, 32, 30, 24, 20, 16)
BG = (235, 232, 225, 255)  # #EBE8E1
INK = (22, 21, 19, 255)  # #161513


def _hex(cx: float, cy: float, radius: float) -> list[tuple[float, float]]:
    return [
        (
            cx + radius * math.cos(math.radians(-90 + i * 60)),
            cy + radius * math.sin(math.radians(-90 + i * 60)),
        )
        for i in range(6)
    ]


def draw_size(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    margin = size * 0.07
    stroke = max(1, round(size * 0.055))
    center = (size - 1) / 2
    radius = size / 2 - margin - stroke / 2
    draw.polygon(_hex(center, center, radius), fill=BG, outline=INK, width=stroke)
    if size < 32:
        side = max(2, round(size * 0.22))
        left = round(center - side / 2)
        top = round(center - side / 2)
        draw.rectangle((left, top, left + side - 1, top + side - 1), fill=INK)
    else:
        bar_w = size * 0.36
        bar_h = max(2, round(size * 0.045))
        bar_x = center - bar_w / 2
        bar_y = center + size * 0.08
        draw.rectangle((bar_x, bar_y, bar_x + bar_w, bar_y + bar_h), fill=INK)
        side = size * 0.18
        left = center - side / 2
        top = bar_y - side - size * 0.05
        draw.rectangle((left, top, left + side, top + side), fill=INK)
    return image


def _dib(image: Image.Image) -> bytes:
    image = image.convert("RGBA")
    width, height = image.size
    raw = image.tobytes("raw", "BGRA")
    stride = width * 4
    pixels = b"".join(raw[y * stride : (y + 1) * stride] for y in range(height - 1, -1, -1))
    mask_stride = ((width + 31) // 32) * 4
    mask = bytes(mask_stride * height)
    header = struct.pack(
        "<IiiHHIIiiII",
        40,
        width,
        height * 2,
        1,
        32,
        0,
        len(pixels) + len(mask),
        0,
        0,
        0,
        0,
    )
    return header + pixels + mask


def write_ico(path: Path, frames: list[Image.Image]) -> None:
    blobs = [_dib(frame) for frame in frames]
    offset = 6 + 16 * len(frames)
    blob = bytearray(struct.pack("<HHH", 0, 1, len(frames)))
    for frame, data in zip(frames, blobs):
        width, height = frame.size
        blob += struct.pack(
            "<BBBBHHII",
            0 if width >= 256 else width,
            0 if height >= 256 else height,
            0,
            0,
            1,
            32,
            len(data),
            offset,
        )
        offset += len(data)
    for data in blobs:
        blob += data
    path.write_bytes(blob)


def main() -> None:
    frames = [draw_size(size) for size in SIZES]
    write_ico(OUT, frames)
    frames[0].save(OUT.with_name("preview-256.png"))
    small = frames[-1].resize((128, 128), Image.Resampling.NEAREST)
    small.save(OUT.with_name("preview-16.png"))
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
