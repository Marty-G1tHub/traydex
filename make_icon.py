#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Traydex 程序图标：托盘上的一枚方块，实心剪影（paper-ink-ui 图标质感规范）。

Texture spec (2026-12-24, from the reference icon): matte flat stamp.
Flat-top rounded hexagon, surface fill, hairline line border, one giant
solid accent silhouette with surface negative space. No ink, no gradient,
no shadow, no gloss, no bevel. Pure standard library.
"""
import math
import struct
import sys
from pathlib import Path

SURFACE = (0xF6, 0xF4, 0xEE)
LINE = (0xD4, 0xCF, 0xC5)
ACCENT = (0x24, 0x3F, 0x38)
SIZES = [256, 128, 64, 60, 48, 40, 36, 32, 30, 24, 20, 16]
MARK = "tray"


def _seg(u, v, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    t = ((u - x1) * dx + (v - y1) * dy) / (dx * dx + dy * dy)
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return math.hypot(u - (x1 + t * dx), v - (y1 + t * dy))


def _rrect(u, v, cx, cy, hw, hh, r):
    qx = abs(u - cx) - (hw - r)
    qy = abs(v - cy) - (hh - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def _mark(u, v, size):
    """True where the solid accent silhouette sits. Unit coords, center 0,0."""
    small = size <= 24
    if MARK == "tray":
        if math.hypot(u, v + 0.060) <= 0.070:
            return False  # surface negative-space dot
        if _rrect(u, v, 0, -0.060, 0.200, 0.200, 0.060) <= 0:
            return True
        return _rrect(u, v, 0, 0.245, 0.300, 0.045, 0.030) <= 0
    return False


def render(size):
    ss = 6 if size <= 32 else 4 if size <= 64 else 3 if size <= 128 else 2
    apothem = 0.409          # flat-top hexagon: width 0.944, height 0.818
    corner = 0.055           # rounded vertices, about 14px at 256
    border = max(1.0 / size, 0.008)   # hairline, 2px at 256, 1px floor
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            acc = surf = line = 0
            for sy in range(ss):
                v = (y + (sy + 0.5) / ss) / size - 0.5
                for sx in range(ss):
                    u = (x + (sx + 0.5) / ss) / size - 0.5
                    d = max(abs(v), abs(0.8660254 * u + 0.5 * v),
                            abs(-0.8660254 * u + 0.5 * v)) - (apothem - corner)
                    if d > corner:
                        continue
                    if d > corner - border:
                        line += 1
                    elif _mark(u, v, size):
                        acc += 1
                    else:
                        surf += 1
            total = acc + surf + line
            if total == 0:
                row.append((0, 0, 0, 0))
            else:
                row.append((
                    round((ACCENT[0] * acc + SURFACE[0] * surf + LINE[0] * line) / total),
                    round((ACCENT[1] * acc + SURFACE[1] * surf + LINE[1] * line) / total),
                    round((ACCENT[2] * acc + SURFACE[2] * surf + LINE[2] * line) / total),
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
