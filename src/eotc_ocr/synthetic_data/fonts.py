"""Font discovery for local Ethiopic rendering."""

from __future__ import annotations

from pathlib import Path

from PIL import ImageFont

from eotc_ocr.utils.resources import resource_path

DEFAULT_FONT_CANDIDATES = (
    resource_path("synthetic/fonts/NotoSansEthiopic-Regular.ttf"),
    Path("C:/Windows/Fonts/nyala.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansEthiopic-Regular.ttf"),
    Path("/usr/share/fonts/truetype/abyssinica/AbyssinicaSIL-Regular.ttf"),
)


def resolve_font_paths(configured_paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    resolved: list[Path] = []
    for path in [*configured_paths, *DEFAULT_FONT_CANDIDATES]:
        if path.exists() and path not in seen:
            resolved.append(path)
            seen.add(path)
    return resolved


def load_font(font_path: Path, font_size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(font_path), font_size)
