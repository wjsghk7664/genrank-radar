"""Pure-stdlib 1200x630 PNG Open Graph image generator for Salkka-Malkka / GenRank.

Zero external dependencies (uses only Python's standard zlib + struct) so Render's
lightweight Python runtime serves genuine `image/png` Open Graph previews with 0ms build cost.
"""

from __future__ import annotations

import struct
import zlib

# Crisp 5x7 uppercase/ASCII pixel font for clean technical/editorial OG card labels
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
    "%": ("11001", "11010", "00100", "00100", "01011", "10011", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)


def _fill_rect(
    buf: bytearray, w: int, h: int, x0: int, y0: int, x1: int, y1: int, rgb: tuple[int, int, int]
) -> None:
    x0 = max(0, min(w, x0))
    x1 = max(0, min(w, x1))
    y0 = max(0, min(h, y0))
    y1 = max(0, min(h, y1))
    if x1 <= x0 or y1 <= y0:
        return
    r, g, b = rgb
    row_bytes = bytes((r, g, b)) * (x1 - x0)
    stride = w * 3
    for y in range(y0, y1):
        start = y * stride + x0 * 3
        buf[start : start + len(row_bytes)] = row_bytes


def _draw_text(
    buf: bytearray,
    w: int,
    h: int,
    x: int,
    y: int,
    text: str,
    scale: int,
    rgb: tuple[int, int, int],
) -> None:
    cursor = x
    for ch in text.upper():
        glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
        for row_i, row_bits in enumerate(glyph):
            for col_i, bit in enumerate(row_bits):
                if bit == "1":
                    _fill_rect(
                        buf,
                        w,
                        h,
                        cursor + col_i * scale,
                        y + row_i * scale,
                        cursor + (col_i + 1) * scale,
                        y + (row_i + 1) * scale,
                        rgb,
                    )
        cursor += 6 * scale


def render_og_card_png(
    label: str = "BLIND BUY TEST",
    headline: str = "SALKKA-MALKKA",
    metric_line: str = "GENRANK.COM LIVE DATA",
    week_label: str = "WEEK 2026-12-27",
    bar_a_pct: float = 16.4,
    bar_b_pct: float = 8.4,
) -> bytes:
    """Render a clean 1200x630 warm-paper editorial PNG for Open Graph sharing."""
    w, h = 1200, 630
    paper = (247, 244, 237)
    card = (255, 253, 248)
    ink = (23, 22, 20)
    muted = (98, 94, 86)
    rule = (218, 211, 198)
    vermilion = (200, 67, 29)
    pine = (27, 102, 71)
    track = (235, 230, 220)

    buf = bytearray(bytes(paper) * (w * h))

    # Crisp editorial frame & top rule
    _fill_rect(buf, w, h, 48, 44, w - 48, h - 44, card)
    _fill_rect(buf, w, h, 48, 44, w - 48, 46, rule)
    _fill_rect(buf, w, h, 48, h - 46, w - 48, h - 44, rule)
    _fill_rect(buf, w, h, 48, 44, 50, h - 44, rule)
    _fill_rect(buf, w, h, w - 50, 44, w - 48, h - 44, rule)
    _fill_rect(buf, w, h, 48, 44, w - 48, 52, vermilion)

    # Top kicker & week stamp
    safe_label = "".join(c for c in label if ord(c) < 128)[:34] or "BLIND BUY CHECK"
    safe_head = "".join(c for c in headline if ord(c) < 128)[:22] or "SALKKA-MALKKA"
    safe_metric = "".join(c for c in metric_line if ord(c) < 128)[:38] or "GENRANK API V2"
    safe_week = "".join(c for c in week_label if ord(c) < 128)[:24] or "WEEK LIVE"

    _draw_text(buf, w, h, 92, 92, safe_label, 4, vermilion)
    _draw_text(buf, w, h, 92, 152, safe_head, 10, ink)
    _draw_text(buf, w, h, 92, 248, safe_metric, 4, muted)
    _fill_rect(buf, w, h, 92, 300, w - 92, 302, rule)

    # Two proportional comparison bars (Candidate A vs Candidate B evidence)
    max_bar_w = 760
    max_val = max(bar_a_pct, bar_b_pct, 10.0)
    wa = max(24, int(max_bar_w * min(1.0, max(0.0, bar_a_pct) / max_val)))
    wb = max(24, int(max_bar_w * min(1.0, max(0.0, bar_b_pct) / max_val)))

    _draw_text(buf, w, h, 92, 336, f"OPTION A  {bar_a_pct:.1f}%", 4, ink)
    _fill_rect(buf, w, h, 92, 376, 92 + max_bar_w, 404, track)
    _fill_rect(buf, w, h, 92, 376, 92 + wa, 404, vermilion)

    _draw_text(buf, w, h, 92, 430, f"OPTION B  {bar_b_pct:.1f}%", 4, ink)
    _fill_rect(buf, w, h, 92, 470, 92 + max_bar_w, 498, track)
    _fill_rect(buf, w, h, 92, 470, 92 + wb, 498, pine)

    # Footer provenance line
    _fill_rect(buf, w, h, 92, 526, w - 92, 528, rule)
    _draw_text(buf, w, h, 92, 544, f"SOURCE: GENRANK.COM   |   {safe_week}", 3, muted)

    # Pack PNG with scanline filter type 0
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
