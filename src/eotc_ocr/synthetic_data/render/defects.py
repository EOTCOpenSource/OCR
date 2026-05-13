"""Defect simulation helpers with safe bbox drawing."""

from __future__ import annotations

import random
from typing import Any

from PIL import Image, ImageDraw

from eotc_ocr.synthetic_data.config import SyntheticPageConfig


def safe_bbox(bbox: list[int] | tuple[int, int, int, int], width: int, height: int) -> list[int] | None:
    x1, y1, x2, y2 = [int(v) for v in bbox]
    x1, x2 = sorted((max(0, min(width, x1)), max(0, min(width, x2))))
    y1, y2 = sorted((max(0, min(height, y1)), max(0, min(height, y2))))
    if x2 <= x1 or y2 <= y1:
        return None
    return [x1, y1, x2, y2]


def _clear_rgba_rect(layer: Image.Image, bbox: list[int]) -> None:
    patch = Image.new("RGBA", (bbox[2] - bbox[0], bbox[3] - bbox[1]), (0, 0, 0, 0))
    layer.paste(patch, (bbox[0], bbox[1]))


def apply_char_erosion(layer: Image.Image, rng: random.Random, config: SyntheticPageConfig, local_chars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    probability = float(config.degradation.get("char_erosion_probability", 0.0))
    defects: list[dict[str, Any]] = []
    if probability <= 0:
        return defects
    draw = ImageDraw.Draw(layer, "RGBA")
    for char_index, char in enumerate(local_chars):
        if char["text"].isspace() or rng.random() > probability:
            continue
        x1, y1, x2, y2 = [int(value) for value in char["bbox_xyxy"]]
        if x2 <= x1 or y2 <= y1:
            continue
        pad_x = max(1, (x2 - x1) // 5)
        pad_y = max(1, (y2 - y1) // 5)
        bbox = safe_bbox([rng.randint(x1, x2) - pad_x, rng.randint(y1, y2) - pad_y, rng.randint(x1, x2) + pad_x, rng.randint(y1, y2) + pad_y], layer.width, layer.height)
        if not bbox:
            continue
        draw.ellipse(bbox, fill=(236, 224, 188, rng.randint(130, 245)))
        defects.append({"kind": "char_erosion_patch", "char_index": char_index, "char_text": char["text"], "local_bbox_xyxy": bbox, "description": "Small erosion patch cutting part of an individual character."})
    return defects


def apply_line_defects(layer: Image.Image, rng: random.Random, config: SyntheticPageConfig, color: tuple[int, int, int]) -> list[dict[str, Any]]:
    defects: list[dict[str, Any]] = []
    degradation = config.degradation
    if rng.random() < float(degradation.get("line_edge_cut_probability", 0.0)):
        edge = rng.choice(["left", "right"])
        fraction = rng.uniform(0.01, 0.10)
        cut_w = max(1, int(layer.width * fraction))
        raw = [0, 0, cut_w, layer.height] if edge == "left" else [layer.width - cut_w, 0, layer.width, layer.height]
        bbox = safe_bbox(raw, layer.width, layer.height)
        if bbox:
            _clear_rgba_rect(layer, bbox)
            defects.append({"kind": "line_edge_cut", "edge": edge, "fraction_of_line_width": round(fraction, 4), "local_bbox_xyxy": bbox, "description": "Transparent edge cut simulating cropped or torn line text."})
    if rng.random() < float(degradation.get("partial_line_fade_probability", 0.0)):
        fade_w = rng.randint(max(4, layer.width // 10), max(5, layer.width // 2))
        fade_h = rng.randint(max(4, layer.height // 4), max(5, layer.height))
        x = rng.randint(0, max(0, layer.width - fade_w))
        y = rng.randint(0, max(0, layer.height - fade_h))
        bbox = safe_bbox([x, y, x + fade_w, y + fade_h], layer.width, layer.height)
        if bbox:
            alpha = rng.randint(55, 145)
            ImageDraw.Draw(layer, "RGBA").rectangle(bbox, fill=(238, 226, 188, alpha))
            defects.append({"kind": "partial_line_fade", "local_bbox_xyxy": bbox, "fade_alpha": alpha, "base_rgb": list(color), "description": "Localized faded ink patch over part of a line."})
    return defects


def apply_grunge_texture(page: Image.Image, rng: random.Random, config: SyntheticPageConfig) -> list[dict[str, Any]]:
    probability = float(config.degradation.get("grunge_texture_probability", 0.0))
    strength = float(config.degradation.get("grunge_texture_strength", 0.0))
    if probability <= 0 or strength <= 0 or rng.random() > probability:
        return []
    defects: list[dict[str, Any]] = []
    draw = ImageDraw.Draw(page, "RGBA")
    for index in range(int(35 + 180 * strength)):
        w = rng.randint(max(4, page.width // 140), max(6, page.width // 18))
        h = rng.randint(max(3, page.height // 240), max(5, page.height // 35))
        x = rng.randint(-w, page.width)
        y = rng.randint(-h, page.height)
        bbox = safe_bbox([x, y, x + w, y + h], page.width, page.height)
        if not bbox:
            continue
        alpha = rng.randint(8, int(18 + 65 * strength))
        shade = rng.randint(20, 110)
        (draw.ellipse if rng.random() < 0.55 else draw.rectangle)(bbox, fill=(shade, shade, shade, alpha))
        if index < 24:
            defects.append({"kind": "grunge_texture_patch", "patch_index": index, "bbox_xyxy": bbox, "alpha": alpha, "description": "Old scanned-page dirt, smudge, or photocopy texture patch."})
    return defects


def apply_page_defects(page: Image.Image, rng: random.Random, config: SyntheticPageConfig, text_area: list[int]) -> list[dict[str, Any]]:
    defects = apply_grunge_texture(page, rng, config)
    draw = ImageDraw.Draw(page, "RGBA")
    degradation = config.degradation
    if rng.random() < float(degradation.get("scan_crop_probability", 0.0)):
        edge = rng.choice(["left", "right", "top", "bottom"])
        max_cut = int((page.width if edge in {"left", "right"} else page.height) * 0.10)
        cut = rng.randint(max(1, max_cut // 8), max(2, max_cut))
        boxes = {"left": [text_area[0], text_area[1], text_area[0] + cut, text_area[3]], "right": [text_area[2] - cut, text_area[1], text_area[2], text_area[3]], "top": [text_area[0], text_area[1], text_area[2], text_area[1] + cut], "bottom": [text_area[0], text_area[3] - cut, text_area[2], text_area[3]]}
        bbox = safe_bbox(boxes[edge], page.width, page.height)
        if bbox:
            draw.rectangle(bbox, fill=(226, 214, 176, rng.randint(205, 255)))
            defects.append({"kind": "scan_crop_text_cut", "edge": edge, "cut_pixels": cut, "max_fraction_of_page_edge": 0.10, "bbox_xyxy": bbox, "description": "Opaque scan-crop patch that can cut up to 10 percent of text-area edge content."})
    if rng.random() < float(degradation.get("center_erosion_probability", 0.0)):
        cx = (text_area[0] + text_area[2]) / 2
        cy = (text_area[1] + text_area[3]) / 2
        for index in range(rng.randint(1, int(degradation.get("center_erosion_max_patches", 6)))):
            rx = rng.randint(max(12, page.width // 80), max(18, page.width // 12))
            ry = rng.randint(max(12, page.height // 100), max(18, page.height // 14))
            x = int(rng.gauss(cx, page.width * 0.16))
            y = int(rng.gauss(cy, page.height * 0.18))
            bbox = safe_bbox([x - rx, y - ry, x + rx, y + ry], page.width, page.height)
            if bbox:
                alpha = rng.randint(45, 175)
                draw.ellipse(bbox, fill=(230, 218, 182, alpha))
                defects.append({"kind": "center_erosion_patch", "patch_index": index, "bbox_xyxy": bbox, "alpha": alpha, "center_xy": [x, y], "description": "Central paper or ink erosion patch with explicit coordinates."})
    return defects
