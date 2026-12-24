#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Traydex 程序图标：托盘上的一枚方块。

Five-layer tokens (2026-12-24): surface fill, ink single-weight line,
one accent element, rounded hexagon. Pure standard library.
"""
import math
import struct
import sys
from pathlib import Path

SURFACE = (0xF6, 0xF4, 0xEE)
INK = (0x16, 0x15, 0x13)
ACCENT = (0x24, 0x3F, 0x38)
SIZES = [256, 128, 64, 60, 48, 40, 36, 32, 30, 24, 20, 16]
MARK = "tray"
COS30 = math.cos(math.radians(30))


def _seg(u, v, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    t = ((u - x1) * dx + (v - y1) * dy) / (dx * dx + dy * dy)
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return math.hypot(u - (x1 + t * dx), v - (y1 + t * dy))


def _rrect(u, v, cx, cy, hw, hh, r):
    qx = abs(u - cx) - (hw - r)
    qy = abs(v - cy) - (hh - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def _mark(u, v, size, w):
    """Return 1 for ink, 2 for accent, 0 for none. Unit coords, center 0,0.

    标记：圆角方块描边（通知区图标）加深绿圆点，下方一道托盘基线。
    深绿只用在圆点一处。24 档以下方块转实心，圆点保留，基线保留。
    """
    hw = w / 2
    small = size <= 24
    tile = _rrect(u, v, 0, -0.070, 0.115, 0.115, 0.035)
    if math.hypot(u, v + 0.070) <= 0.045:
        return 2
    if small:
        if tile <= 0:
            return 1
    elif abs(tile) <= hw:
        return 1
    if _seg(u, v, -0.225, 0.165, 0.225, 0.165) <= hw:
        return 1
    return 0


def render(size):
    ss = 6 if size <= 32 else 4 if size <= 64 else 3 if size <= 128 else 2
    w = max(1.5 / size, 0.034)       # single line weight, floor for small sizes
    margin = 0.088                   # about 24px at 256, spacing step
    corner = 0.060                   # about 12px at 256, card radius
    apothem = (0.5 - margin) * COS30 - corner
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            ink = acc = surf = 0
            for sy in range(ss):
                v = (y + (sy + 0.5) / ss) / size - 0.5
                for sx in range(ss):
                    u = (x + (sx + 0.5) / ss) / size - 0.5
                    d = max(abs(u), abs(0.5 * u + 0.8660254 * v),
                            abs(-0.5 * u + 0.8660254 * v)) - apothem - corner
                    if d > 0:
                        continue
                    if d >= -w:
                        ink += 1
                        continue
                    m = _mark(u, v, size, w)
                    if m == 1:
                        ink += 1
                    elif m == 2:
                        acc += 1
                    else:
                        surf += 1
            total = ink + acc + surf
            if total == 0:
                row.append((0, 0, 0, 0))
            else:
                row.append((
                    round((INK[0] * ink + ACCENT[0] * acc + SURFACE[0] * surf) / total),
                    round((INK[1] * ink + ACCENT[1] * acc + SURFACE[1] * surf) / total),
                    round((INK[2] * ink + ACCENT[2] * acc + SURFACE[2] * surf) / total),
                    round(255 * total / (ss * ss)),
                ))
        rows.append(row)
    return rows


def _bmp32(size, rows):
    header = struct.pack("<IiiHHIIiiII", 40, size, 2 * size, 1, 32, 0,
                         size * size * 4, 0, 0, 0, 0)
    xor = bytearray()
    for y in range(size - 1, -1, -1):
        for r, g, b, a in rows[y]:
            xor += bytes((b, g, r, a))
    mask_row = ((size + 31) // 32) * 4
    return header + bytes(xor) + bytes(mask_row * size)


def write_ico(path):
    images = [(s, _bmp32(s, render(s))) for s in SIZES]
    offset = 6 + 16 * len(images)
    entries = bytearray()
    body = bytearray()
    for size, data in images:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0,
                               1, 32, len(data), offset)
        body += data
        offset += len(data)
    Path(path).write_bytes(struct.pack("<HHH", 0, 1, len(images)) + entries + body)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("tray.ico")
    write_ico(out)
    print(f"written {out} ({out.stat().st_size} bytes, {len(SIZES)} sizes)")
