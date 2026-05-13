"""Procedural non-text EOTC-style ornaments for synthetic pages."""

from __future__ import annotations

import random
from typing import Any

from PIL import Image, ImageDraw

PALETTE = {
    "ink": (28, 28, 30, 230),
    "red": (190, 54, 42, 220),
    "gold": (210, 169, 58, 220),
    "blue": (36, 125, 178, 220),
    "green": (30, 128, 100, 220),
    "cream": (245, 231, 188, 230),
    "skin": (214, 145, 82, 235),
}


def overlaps(a: list[int], b: list[int]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def add_region(regions: list[dict[str, Any]], kind: str, bbox: list[int], text_area: list[int], detail: str, rotation: float = 0.0) -> None:
    overlaps_text = overlaps(bbox, text_area)
    flow_avoidance = overlaps_text and kind in {"holy_image", "clipart"}
    regions.append(
        {
            "id": f"non_text_{len(regions):03d}",
            "non_text_flag": True,
            "content_type": kind,
            "bbox_xyxy": bbox,
            "overlaps_text_area": overlaps_text,
            "text_flow_avoidance": flow_avoidance,
            "occludes_text": False if flow_avoidance else overlaps_text,
            "rotation_degrees": round(rotation, 4),
            "synthetic_style": "procedural_eotc_manuscript",
            "description": detail,
        }
    )


def paste_rotated(page: Image.Image, layer: Image.Image, x0: int, y0: int, angle: float) -> list[int]:
    if abs(angle) < 0.01:
        page.paste(layer, (x0, y0), layer)
        return [x0, y0, x0 + layer.width, y0 + layer.height]
    rotated = layer.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    cx = x0 + layer.width // 2
    cy = y0 + layer.height // 2
    px = int(cx - rotated.width / 2)
    py = int(cy - rotated.height / 2)
    page.paste(rotated, (px, py), rotated)
    return [px, py, px + rotated.width, py + rotated.height]


def draw_checkers(draw: ImageDraw.ImageDraw, bbox: list[int], cell: int) -> None:
    colors = [PALETTE["cream"], PALETTE["ink"], PALETTE["red"], PALETTE["gold"]]
    x0, y0, x1, y1 = bbox
    for y in range(y0, y1, cell):
        for x in range(x0, x1, cell):
            color = colors[((x - x0) // cell + (y - y0) // cell) % len(colors)]
            draw.rectangle([x, y, min(x + cell, x1), min(y + cell, y1)], fill=color)


def draw_rosette(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int) -> None:
    for angle in range(0, 360, 45):
        dx = int(r * 0.7)
        dy = int(r * 0.25)
        draw.ellipse([cx - dx, cy - dy, cx + dx, cy + dy], fill=PALETTE["gold"], outline=PALETTE["ink"], width=1)
    draw.ellipse([cx - r // 4, cy - r // 4, cx + r // 4, cy + r // 4], fill=PALETTE["red"])


def draw_face(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, halo: bool = True) -> None:
    if halo:
        draw.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=PALETTE["gold"], outline=PALETTE["ink"], width=3)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PALETTE["skin"], outline=PALETTE["ink"], width=3)
    draw.ellipse([cx - r // 2, cy - r // 5, cx - r // 6, cy + r // 8], fill=(255, 255, 255, 240), outline=PALETTE["ink"], width=2)
    draw.ellipse([cx + r // 6, cy - r // 5, cx + r // 2, cy + r // 8], fill=(255, 255, 255, 240), outline=PALETTE["ink"], width=2)
    draw.arc([cx - r // 4, cy, cx + r // 4, cy + r // 2], 20, 160, fill=PALETTE["ink"], width=2)
    draw.arc([cx - r // 3, cy + r // 4, cx + r // 3, cy + r], 210, 330, fill=PALETTE["ink"], width=2)


def draw_header_art(page: Image.Image, rng: random.Random, text_area: list[int], page_angle: float = 0.0) -> dict[str, Any]:
    width, _ = page.size
    h = max(80, int((text_area[3] - text_area[1]) * rng.uniform(0.06, 0.12)))
    y0 = max(18, text_area[1] - h - rng.randint(8, 24))
    x0, x1 = max(18, text_area[0] - 20), min(width - 18, text_area[2] + 20)
    layer = Image.new("RGBA", (x1 - x0, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    draw.rectangle([0, 0, layer.width - 1, h - 1], fill=(236, 188, 63, 180), outline=PALETTE["ink"], width=4)
    band_h = max(18, h // 4)
    draw_checkers(draw, [8, 8, layer.width - 8, 8 + band_h], max(14, band_h // 2))
    draw.rectangle([8, h - band_h - 8, layer.width - 8, h - 8], fill=PALETTE["red"], outline=PALETTE["ink"], width=2)
    for cx in range(h, layer.width - h // 2, max(h, 120)):
        draw_face(draw, cx, h // 2 + band_h // 2, max(16, h // 5), halo=False)
    bbox = paste_rotated(page, layer, x0, y0, page_angle)
    return {"kind": "header_art", "bbox": bbox, "rotation": page_angle, "detail": "decorative manuscript header band with angel-face motifs"}


def draw_holy_panel(page: Image.Image, rng: random.Random, text_area: list[int], page_angle: float = 0.0) -> dict[str, Any]:
    width, height = page.size
    margin_w = max(80, text_area[0] - 28)
    panel_w = min(int(width * 0.22), margin_w) if margin_w > 110 else int(width * 0.28)
    panel_h = int(panel_w * rng.uniform(1.15, 1.6))
    if rng.random() < 0.45:
        x0 = rng.randint(text_area[0] + 12, max(text_area[0] + 12, text_area[2] - panel_w - 12))
        max_middle_y = min(text_area[1] + int((text_area[3] - text_area[1]) * 0.55), text_area[3] - panel_h - 40)
        y0 = rng.randint(text_area[1] + 40, max(text_area[1] + 40, max_middle_y))
    else:
        x0 = 24 if text_area[0] > panel_w + 40 else width - panel_w - 24
        y0 = min(max(28, text_area[1] + rng.randint(0, 120)), height - panel_h - 28)
    layer = Image.new("RGBA", (panel_w, panel_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    draw.rectangle([0, 0, panel_w - 1, panel_h - 1], fill=(226, 177, 61, 185), outline=PALETTE["ink"], width=4)
    draw.rectangle([10, 10, panel_w - 10, panel_h - 10], outline=PALETTE["red"], width=4)
    draw_face(draw, panel_w // 2, panel_h // 3, max(18, panel_w // 5), halo=True)
    body = [panel_w // 3, panel_h // 2, panel_w * 2 // 3, panel_h - 18]
    draw.rectangle(body, fill=PALETTE["blue"], outline=PALETTE["ink"], width=3)
    draw.line([body[0], body[1], body[2], body[3]], fill=PALETTE["cream"], width=3)
    bbox = paste_rotated(page, layer, x0, y0, page_angle)
    return {"kind": "holy_image", "bbox": bbox, "rotation": page_angle, "detail": "simplified holy saint manuscript panel"}


def draw_pattern_border(page: Image.Image, rng: random.Random, text_area: list[int], page_angle: float = 0.0) -> dict[str, Any]:
    x0, y0, x1, y1 = text_area
    pad = rng.randint(18, 34)
    raw = [max(8, x0 - pad), max(8, y0 - pad), min(page.width - 8, x1 + pad), min(page.height - 8, y1 + pad)]
    layer = Image.new("RGBA", (raw[2] - raw[0], raw[3] - raw[1]), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    bbox = [0, 0, layer.width - 1, layer.height - 1]
    draw.rectangle(bbox, outline=PALETTE["ink"], width=4)
    for offset in range(8, pad, 12):
        draw.rectangle([bbox[0] + offset, bbox[1] + offset, bbox[2] - offset, bbox[3] - offset], outline=PALETTE["red"], width=2)
    for x in range(bbox[0] + 18, bbox[2] - 18, 34):
        draw.polygon([(x, bbox[1] + 6), (x + 16, bbox[1] + 22), (x + 32, bbox[1] + 6)], fill=PALETTE["green"], outline=PALETTE["ink"])
        draw.polygon([(x, bbox[3] - 6), (x + 16, bbox[3] - 22), (x + 32, bbox[3] - 6)], fill=PALETTE["gold"], outline=PALETTE["ink"])
    rotated_bbox = paste_rotated(page, layer, raw[0], raw[1], page_angle)
    return {"kind": "pattern_border", "bbox": rotated_bbox, "rotation": page_angle, "detail": "geometric page border around text columns"}


def draw_clipart(page: Image.Image, rng: random.Random, text_area: list[int], page_angle: float = 0.0) -> dict[str, Any]:
    size = rng.randint(42, 92)
    candidates = [
        [24, 24, max(25, page.width - size - 24), max(25, text_area[1] - size - 12)],
        [24, min(page.height - size - 24, text_area[3] + 12), max(25, page.width - size - 24), page.height - size - 24],
        [24, text_area[1], max(25, text_area[0] - size - 16), max(text_area[1], text_area[3] - size)],
        [min(page.width - size - 24, text_area[2] + 16), text_area[1], page.width - size - 24, max(text_area[1], text_area[3] - size)],
    ]
    valid = [box for box in candidates if box[0] <= box[2] and box[1] <= box[3]]
    if not valid:
        size = max(28, min(size, text_area[1] - 18, page.width - 48))
        valid = [[24, 12, max(24, page.width - size - 24), max(12, text_area[1] - size - 8)]]
    zone = rng.choice(valid)
    x0 = rng.randint(zone[0], zone[2])
    y0 = rng.randint(zone[1], zone[3])
    bbox = [x0, y0, x0 + size, y0 + size]
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    draw.rectangle([0, 0, size - 1, size - 1], fill=(245, 231, 188, 140), outline=PALETTE["ink"], width=2)
    draw_rosette(draw, size // 2, size // 2, size // 3)
    bbox = paste_rotated(page, layer, x0, y0, page_angle)
    return {"kind": "clipart", "bbox": bbox, "rotation": page_angle, "detail": "small floral cross clipart ornament"}


def apply_non_text_ornaments(page: Image.Image, rng: random.Random, config: Any, text_area: list[int], page_angle: float = 0.0) -> list[dict[str, Any]]:
    probability = float(config.source_mix.get("non_text_ornament_probability", 0.35))
    if rng.random() > max(0.0, min(1.0, probability)):
        return []
    regions: list[dict[str, Any]] = []
    drawers = [draw_header_art, draw_pattern_border, draw_clipart, draw_holy_panel]
    rng.shuffle(drawers)
    count = rng.randint(1, min(3, len(drawers)))
    for drawer in drawers[:count]:
        if drawer in {draw_clipart, draw_holy_panel, draw_header_art, draw_pattern_border}:
            item = drawer(page, rng, text_area, page_angle)
        else:
            item = drawer(page, rng, text_area)
        add_region(regions, item["kind"], item["bbox"], text_area, item["detail"], float(item.get("rotation", 0.0)))
    return regions
