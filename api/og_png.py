"""Pure-stdlib 1200x630 PNG Open Graph card generator for 《마지막 한 모금》.

Zero third-party dependencies (stdlib zlib + struct only). Renders a dark nightstand
glass comparison poster visualizing real hospital water-cutoff divergence.
"""

from __future__ import annotations

import struct
import zlib

_FONT_5X7: dict[str, tuple[str, ...]] = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10011", "10101", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "/": ("00001", "00010", "00100", "00100", "01000", "10000", "00000"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)


def _fill_rect(
    buf: bytearray, w: int, h: int, x0: int, y0: int, x1: int, y1: int, rgb: tuple[int, int, int]
) -> None:
    x0, x1 = max(0, min(w, x0)), max(0, min(w, x1))
    y0, y1 = max(0, min(h, y0)), max(0, min(h, y1))
    if x1 <= x0 or y1 <= y0:
        return
    row_bytes = bytes(rgb) * (x1 - x0)
    stride = w * 3
    for y in range(y0, y1):
        start = y * stride + x0 * 3
        buf[start : start + len(row_bytes)] = row_bytes


def _draw_text(
    buf: bytearray, w: int, h: int, x: int, y: int, text: str, scale: int, rgb: tuple[int, int, int]
) -> None:
    cursor = x
    for ch in text.upper():
        glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
        for ri, row_bits in enumerate(glyph):
            for ci, bit in enumerate(row_bits):
                if bit == "1":
                    _fill_rect(buf, w, h, cursor + ci * scale, y + ri * scale, cursor + (ci + 1) * scale, y + (ri + 1) * scale, rgb)
        cursor += 6 * scale


def render_glass_og_png(
    region_code: str = "SEOUL-GANGNAM",
    headline: str = "THE LAST SIP",
    gap_line: str = "WATER CUTOFF GAP 6.0H",
    week_label: str = "WEEK 2026-12-27",
    water_level_pct: float = 62.0,
) -> bytes:
    """Render a 1200x630 nocturnal glass PNG for Open Graph social sharing."""
    w, h = 1200, 630
    night = (14, 20, 27)
    card = (21, 30, 40)
    rule = (42, 58, 76)
    bone = (238, 242, 245)
    muted = (152, 169, 184)
    water = (74, 179, 200)
    water_top = (122, 209, 226)
    amber = (227, 154, 60)

    buf = bytearray(bytes(night) * (w * h))
    _fill_rect(buf, w, h, 44, 40, w - 44, h - 40, card)
    _fill_rect(buf, w, h, 44, 40, w - 44, 42, rule)
    _fill_rect(buf, w, h, 44, h - 42, w - 44, h - 40, rule)
    _fill_rect(buf, w, h, 44, 40, 46, h - 40, rule)
    _fill_rect(buf, w, h, w - 46, 40, w - 44, h - 40, rule)

    # Left typography block
    s_reg = "".join(c for c in region_code if ord(c) < 128)[:24] or "KOREA"
    s_head = "".join(c for c in headline if ord(c) < 128)[:16] or "THE LAST SIP"
    s_gap = "".join(c for c in gap_line if ord(c) < 128)[:28] or "CHECKUP WATER CLOCK"
    s_wk = "".join(c for c in week_label if ord(c) < 128)[:22] or "WEEK LIVE"

    _draw_text(buf, w, h, 96, 98, f"GENRANK CHECKUP | {s_reg}", 3, water)
    _draw_text(buf, w, h, 96, 164, s_head, 9, bone)
    _draw_text(buf, w, h, 96, 260, s_gap, 4, amber)
    _fill_rect(buf, w, h, 96, 326, 760, 328, rule)
    _draw_text(buf, w, h, 96, 360, "OFFICIAL HOSPITAL PROTOCOL VS AI", 3, muted)
    _draw_text(buf, w, h, 96, 406, "DRAG GLASS TO CHECK LAST WATER TIME", 3, muted)
    _fill_rect(buf, w, h, 96, 496, 760, 498, rule)
    _draw_text(buf, w, h, 96, 520, f"SOURCE: GENRANK.COM  |  {s_wk}", 3, muted)

    # Right tactile water glass illustration
    gx0, gy0, gx1, gy1 = 860, 128, 1086, 496
    # Outer glass walls
    _fill_rect(buf, w, h, gx0, gy0, gx0 + 6, gy1, bone)
    _fill_rect(buf, w, h, gx1 - 6, gy0, gx1, gy1, bone)
    _fill_rect(buf, w, h, gx0, gy1 - 8, gx1, gy1, bone)
    # Water fill proportional to water_level_pct
    lvl = max(12.0, min(88.0, float(water_level_pct)))
    inner_h = (gy1 - 12) - (gy0 + 18)
    fill_h = int(inner_h * (lvl / 100.0))
    wy0 = (gy1 - 12) - fill_h
    _fill_rect(buf, w, h, gx0 + 12, wy0, gx1 - 12, gy1 - 12, water)
    _fill_rect(buf, w, h, gx0 + 12, wy0, gx1 - 12, wy0 + 8, water_top)
    # Amber cutoff tick line inside glass
    cut_y = gy0 + int(inner_h * 0.42)
    _fill_rect(buf, w, h, gx0 - 16, cut_y, gx1 + 16, cut_y + 4, amber)

    stride = w * 3
    raw_rows = bytearray()
    for y in range(h):
        raw_rows.append(0)
        raw_rows.extend(buf[y * stride : (y + 1) * stride])

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)
    compressed = zlib.compress(bytes(raw_rows), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )
