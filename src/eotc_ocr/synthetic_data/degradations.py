"""CPU-friendly document degradation effects."""

from __future__ import annotations

import random
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFilter


@dataclass(frozen=True)
class AppliedDegradation:
    name: str
    strength: float


def add_old_page_background(width: int, height: int, rng: random.Random) -> Image.Image:
    base = Image.new("RGB", (width, height), (228, 214, 174))
    draw = ImageDraw.Draw(base, "RGBA")
    for _ in range(1100):
        x = rng.randrange(width)
        y = rng.randrange(height)
        shade = rng.randint(80, 170)
        alpha = rng.randint(5, 24)
        draw.point((x, y), fill=(shade, max(55, shade - 20), max(35, shade - 45), alpha))
    for _ in range(rng.randint(8, 22)):
        x = rng.randrange(width)
        y = rng.randrange(height)
        radius = rng.randint(18, 95)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(112, 70, 35, rng.randint(12, 36)))
    return base.filter(ImageFilter.GaussianBlur(radius=0.25))


def apply_degradations(image: Image.Image, rng: random.Random, config: dict) -> tuple[Image.Image, list[AppliedDegradation]]:
    applied: list[AppliedDegradation] = []
    if not config.get("enabled", True):
        return image, applied
    result = image.convert("RGB")
    if rng.random() < float(config.get("fade_probability", 0.0)):
        alpha = rng.uniform(0.04, 0.18)
        result = Image.blend(result, Image.new("RGB", result.size, (238, 226, 188)), alpha)
        applied.append(AppliedDegradation("faded_ink_and_page", alpha))
    if rng.random() < float(config.get("noise_probability", 0.0)):
        draw = ImageDraw.Draw(result, "RGBA")
        for _ in range(rng.randint(180, 650)):
            draw.point((rng.randrange(result.width), rng.randrange(result.height)), fill=(30, 25, 18, rng.randint(10, 48)))
        applied.append(AppliedDegradation("speckle_noise", 1.0))
    if rng.random() < float(config.get("stain_probability", 0.0)):
        draw = ImageDraw.Draw(result, "RGBA")
        for _ in range(rng.randint(2, 7)):
            x = rng.randrange(result.width)
            y = rng.randrange(result.height)
            rx = rng.randint(30, 180)
            ry = rng.randint(18, 150)
            draw.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(95, 55, 20, rng.randint(12, 34)))
        result = result.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.1, 0.55)))
        applied.append(AppliedDegradation("aged_stains", 1.0))
    return result, applied
