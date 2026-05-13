"""Unicode helpers for Ethiopic OCR labels."""

from __future__ import annotations

import unicodedata

ETHIOPIC_RANGES: tuple[tuple[str, int, int], ...] = (
    ("ethiopic", 0x1200, 0x137F),
    ("ethiopic_supplement", 0x1380, 0x139F),
    ("ethiopic_extended", 0x2D80, 0x2DDF),
    ("ethiopic_extended_a", 0xAB00, 0xAB2F),
    ("ethiopic_extended_b", 0x1E7E0, 0x1E7FF),
)


def iter_ethiopic_chars() -> list[dict[str, str]]:
    chars: list[dict[str, str]] = []
    for block, start, end in ETHIOPIC_RANGES:
        for codepoint in range(start, end + 1):
            char = chr(codepoint)
            name = unicodedata.name(char, "")
            if name:
                chars.append(
                    {
                        "char": char,
                        "codepoint": f"U+{codepoint:04X}",
                        "unicode_name": name,
                        "block": block,
                    }
                )
    return chars


ETHIOPIC_CHAR_SET = {item["char"] for item in iter_ethiopic_chars()}
ETHIOPIC_SUPPLEMENT_CHAR_SET = {item["char"] for item in iter_ethiopic_chars() if item["block"] == "ethiopic_supplement"}
DIQALA_CHAR_SET = set("ኳሟጧቋኟቷቧቿኋዃዟዷጇጔጟጯጷፗ")


def ethiopic_block(char: str) -> str | None:
    for block, start, end in ETHIOPIC_RANGES:
        if start <= ord(char) <= end:
            return block
    return None


def is_ethiopic_char(char: str) -> bool:
    return char in ETHIOPIC_CHAR_SET


def is_ethiopic_supplement_char(char: str) -> bool:
    return char in ETHIOPIC_SUPPLEMENT_CHAR_SET


def is_diqala_char(char: str) -> bool:
    return char in DIQALA_CHAR_SET
