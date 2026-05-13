"""Minimal TrueType cmap reader for filtering unsupported glyphs."""

from __future__ import annotations

import struct
from functools import lru_cache
from pathlib import Path


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from(">H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from(">I", data, offset)[0]


def _table(data: bytes, tag: bytes) -> bytes:
    count = _u16(data, 4)
    for index in range(count):
        offset = 12 + index * 16
        if data[offset : offset + 4] == tag:
            start = _u32(data, offset + 8)
            length = _u32(data, offset + 12)
            return data[start : start + length]
    return b""


def _format4_chars(table: bytes) -> set[int]:
    seg_count = _u16(table, 6) // 2
    end = 14
    start = end + 2 + seg_count * 2
    chars: set[int] = set()
    for idx in range(seg_count):
        end_code = _u16(table, end + idx * 2)
        start_code = _u16(table, start + idx * 2)
        if end_code == 0xFFFF:
            continue
        chars.update(range(start_code, end_code + 1))
    return chars


def _format12_chars(table: bytes) -> set[int]:
    group_count = _u32(table, 12)
    chars: set[int] = set()
    for idx in range(group_count):
        offset = 16 + idx * 12
        start = _u32(table, offset)
        end = _u32(table, offset + 4)
        chars.update(range(start, end + 1))
    return chars


@lru_cache(maxsize=16)
def supported_codepoints(font_path: str) -> frozenset[int]:
    data = Path(font_path).read_bytes()
    cmap = _table(data, b"cmap")
    if not cmap:
        return frozenset()
    count = _u16(cmap, 2)
    supported: set[int] = set()
    for index in range(count):
        sub_offset = _u32(cmap, 4 + index * 8 + 4)
        table = cmap[sub_offset:]
        fmt = _u16(table, 0)
        if fmt == 4:
            supported.update(_format4_chars(table))
        elif fmt == 12:
            supported.update(_format12_chars(table))
    return frozenset(supported)


def filter_supported_chars(chars: list[str] | set[str], font_path: str | Path) -> list[str]:
    codepoints = supported_codepoints(str(font_path))
    if not codepoints:
        return sorted(chars)
    return sorted({char for char in chars if ord(char) in codepoints})
