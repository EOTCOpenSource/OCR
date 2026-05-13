"""Reconstruct a synthetic page image from a JSON label."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from eotc_ocr.synthetic_data.degradations import add_old_page_background, apply_degradations
from eotc_ocr.synthetic_data.fonts import load_font, resolve_font_paths


def load_label(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _font_for_label(label: dict[str, Any]):
    font_size = int(label["page"].get("render_font_size_px", 37))
    font_paths = resolve_font_paths([])
    if not font_paths:
        raise FileNotFoundError("No Ethiopic-capable font found for reconstruction.")
    return load_font(font_paths[0], font_size)


def reconstruct_image(label: dict[str, Any]) -> Image.Image:
    width = int(label["image"]["width"])
    height = int(label["image"]["height"])
    seed = int(label.get("generator", {}).get("seed", 1337)) + int(label.get("generator", {}).get("sample_index", 0))
    rng = random.Random(seed)
    image = add_old_page_background(width, height, rng)
    font = _font_for_label(label)

    text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for line in label.get("lines", []):
        words = line.get("words") or []
        if not words:
            continue
        line_box = line.get("bbox_xyxy") or []
        if len(line_box) == 4:
            minx, miny, maxx, maxy = [int(value) for value in line_box]
        else:
            minx = max(0, int(min(word["bbox_xyxy"][0] for word in words)) - 10)
            miny = max(0, int(min(word["bbox_xyxy"][1] for word in words)) - 18)
            maxx = min(width, int(max(word["bbox_xyxy"][2] for word in words)) + 18)
            maxy = min(height, int(max(word["bbox_xyxy"][3] for word in words)) + 24)
        line_w = max(1, maxx - minx)
        line_h = max(1, maxy - miny)
        line_layer = Image.new("RGBA", (line_w, line_h), (0, 0, 0, 0))
        line_draw = ImageDraw.Draw(line_layer)
        for word in words:
            rgb = word.get("rgb", line.get("rgb", [25, 25, 25]))
            fill = (int(rgb[0]), int(rgb[1]), int(rgb[2]), 222)
            x1, y1, _, _ = word["bbox_xyxy"]
            line_draw.text((int(x1) - minx, int(y1) - miny - 8), word["text"], font=font, fill=fill)
        angle = float(line.get("rotation_degrees", 0.0))
        rotated = line_layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        px = int(minx - (rotated.width - line_w) / 2)
        py = int(miny - (rotated.height - line_h) / 2)
        text_layer.alpha_composite(rotated, (px, py))

    text_layer = text_layer.filter(ImageFilter.GaussianBlur(0.18))
    image = Image.alpha_composite(image.convert("RGBA"), text_layer).convert("RGB")
    page_degradation = {"enabled": True, "fade_probability": 0.35, "noise_probability": 0.7, "stain_probability": 0.35}
    image, _ = apply_degradations(image, rng, page_degradation)
    return image


def reconstruct_file(label_path: str | Path, output_path: str | Path | None = None) -> Path:
    label_path = Path(label_path)
    label = load_label(label_path)
    output = Path(output_path) if output_path else label_path.with_name(f"{label_path.stem}_reconstructed.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    image = reconstruct_image(label)
    dpi = int(label["image"].get("dpi", 300))
    image.save(output, dpi=(dpi, dpi))
    return output
