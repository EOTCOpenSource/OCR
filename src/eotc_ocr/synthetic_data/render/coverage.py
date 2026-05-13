"""Character coverage text planning for OCR classifier training."""

from __future__ import annotations

import random
from typing import Any

from eotc_ocr.synthetic_data.ethiopic import DIQALA_CHAR_SET, iter_ethiopic_chars


def coverage_chars(supported_chars: list[str] | None = None) -> list[str]:
    if supported_chars:
        return sorted(set(supported_chars))
    chars = [item["char"] for item in iter_ethiopic_chars()]
    return sorted(set(chars) | DIQALA_CHAR_SET)


def build_coverage_lines(
    sample_index: int,
    seed: int,
    source_mix: dict[str, Any],
    supported_chars: list[str] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    if not bool(source_mix.get("char_coverage_enabled", True)):
        return [], {"enabled": False, "characters": []}
    probability = max(0.0, min(1.0, float(source_mix.get("char_coverage_page_probability", 0.55))))
    rng = random.Random(seed * 1000003 + sample_index)
    if rng.random() > probability:
        return [], {"enabled": False, "characters": []}
    chars = coverage_chars(supported_chars)
    per_page = max(8, min(96, int(source_mix.get("char_coverage_chars_per_page", 36))))
    start = (sample_index * per_page) % len(chars)
    selected = [chars[(start + offset) % len(chars)] for offset in range(per_page)]
    rng.shuffle(selected)
    words = ["".join(selected[i : i + rng.randint(2, 5)]) for i in range(0, len(selected), 4)]
    lines = [" ".join(words[i : i + 5]) for i in range(0, len(words), 5)]
    return lines, {
        "enabled": True,
        "characters": selected,
        "character_count": len(selected),
        "source": "font_supported_ethiopic_unicode_ranges_plus_diqala",
    }
