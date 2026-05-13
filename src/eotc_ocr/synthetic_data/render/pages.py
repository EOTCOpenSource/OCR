"""Synthetic Ethiopic book-page renderer."""

from __future__ import annotations

import random
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from eotc_ocr.synthetic_data.config import SyntheticPageConfig
from eotc_ocr.synthetic_data.corpora import CorpusSampler
from eotc_ocr.synthetic_data.degradations import add_old_page_background, apply_degradations
from eotc_ocr.synthetic_data.ethiopic import (
    DIQALA_CHAR_SET,
    ETHIOPIC_SUPPLEMENT_CHAR_SET,
    ethiopic_block,
    iter_ethiopic_chars,
    is_diqala_char,
    is_ethiopic_char,
    is_ethiopic_supplement_char,
)
from eotc_ocr.synthetic_data.fonts import load_font, resolve_font_paths
from eotc_ocr.synthetic_data.font_support import filter_supported_chars
from eotc_ocr.synthetic_data.render.coverage import build_coverage_lines
from eotc_ocr.synthetic_data.render.defects import apply_char_erosion, apply_line_defects, apply_page_defects
from eotc_ocr.synthetic_data.render.ornaments import apply_non_text_ornaments

COLOR_FAMILIES: tuple[tuple[str, tuple[int, int, int], float], ...] = (
    ("black", (20, 22, 28), 0.65),
    ("gray", (82, 78, 74), 0.20),
    ("red", (170, 35, 28), 0.10),
    ("sepia", (98, 61, 33), 0.03),
    ("blue_black", (21, 34, 48), 0.02),
)

SPECIAL_CHAR_GLYPHS = sorted(ETHIOPIC_SUPPLEMENT_CHAR_SET | DIQALA_CHAR_SET)


def probability_hit_by_index(sample_index: int, seed: int, probability: float) -> bool:
    probability = max(0.0, min(1.0, probability))
    if probability <= 0:
        return False
    interval = max(1, round(1.0 / probability))
    return (sample_index + seed) % interval == 0


def inject_special_chars(
    text: str,
    rng: random.Random,
    enabled: bool,
    rate: float,
    glyphs: list[str] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    glyphs = glyphs or SPECIAL_CHAR_GLYPHS
    if not enabled or not glyphs:
        return text, []
    chars = list(text)
    insertions: list[dict[str, Any]] = []
    insert_count = max(1, min(6, round(max(0.01, rate) * max(1, len(chars)) / 8)))
    for _ in range(insert_count):
        positions = [index for index, value in enumerate(chars) if value != " "]
        position = rng.choice(positions) if positions else rng.randint(0, len(chars))
        char = rng.choice(glyphs)
        chars.insert(position, char)
        insertions.append(
            {
                "char": char,
                "index": position,
                "unicode_block": ethiopic_block(char),
                "is_ethiopic_supplement": is_ethiopic_supplement_char(char),
                "is_diqala": is_diqala_char(char),
            }
        )
    return "".join(chars), insertions


def choose_page_dimensions(config: SyntheticPageConfig, rng: random.Random) -> tuple[int, int, str]:
    if config.random_page_size_enabled and config.page_size_presets:
        preset = rng.choice(config.page_size_presets)
        return int(preset["width"]), int(preset["height"]), str(preset.get("name", "custom"))
    return config.page_width, config.page_height, "custom"


def choose_page_font(font_paths: list[Path], config: SyntheticPageConfig, rng: random.Random) -> Path:
    if rng.random() < config.dominant_font_probability:
        return font_paths[0]
    return rng.choice(font_paths)


def choose_column_count(config: SyntheticPageConfig, rng: random.Random) -> int:
    if config.column_mode == "one_column_single_language":
        return 1
    if config.column_mode == "two_columns":
        return 2
    return rng.choice(config.columns)


def choose_language_plan(column_count: int, config: SyntheticPageConfig, rng: random.Random) -> dict[str, Any]:
    languages = list(config.source_mix.get("languages", ["amharic", "tigrinya", "geez"]))
    mode = str(config.source_mix.get("language_mode", "mixed_per_line"))
    if config.column_mode == "one_column_single_language":
        mode = "single_per_page"
    if mode == "single_per_page":
        language = rng.choice(languages)
        return {"mode": mode, "page_language": language, "column_languages": [language for _ in range(column_count)]}
    if mode == "mixed_per_column" and column_count >= 2:
        pair = rng.sample(languages, 2)
        return {"mode": mode, "page_language": None, "column_languages": pair[:column_count], "parallel_columns": True}
    return {"mode": "mixed_per_line", "page_language": None, "column_languages": [None for _ in range(column_count)]}


def choose_weighted_color(rng: random.Random) -> tuple[str, tuple[int, int, int]]:
    roll = rng.random()
    total = 0.0
    for family, rgb, weight in COLOR_FAMILIES:
        total += weight
        if roll <= total:
            return family, tuple(max(0, min(255, channel + rng.randint(-12, 12))) for channel in rgb)
    family, rgb, _ = COLOR_FAMILIES[-1]
    return family, rgb


def apply_page_temperature(page: Image.Image, temperature: int) -> Image.Image:
    temperature = max(0, min(100, int(temperature)))
    if temperature == 50:
        return page
    overlay_color = (246, 229, 178) if temperature > 50 else (218, 220, 215)
    alpha = abs(temperature - 50) / 50 * 0.18
    return Image.blend(page.convert("RGB"), Image.new("RGB", page.size, overlay_color), alpha)


def choose_font_size(config: SyntheticPageConfig, rng: random.Random) -> int:
    if rng.random() < config.preferred_font_probability:
        return rng.choice(config.preferred_font_size_points)
    return rng.choice(config.font_size_points)


def text_bbox(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font: Any) -> tuple[int, int, int, int]:
    bbox = draw.textbbox(xy, text, font=font)
    return int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])


def split_word_boxes(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, font: Any) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    cursor = x
    for index, word in enumerate(text.split()):
        bbox = text_bbox(draw, (cursor, y), word, font)
        words.append({"id": f"word_{index:03d}", "text": word, "bbox_xyxy": list(bbox), "color_family": None})
        cursor = text_bbox(draw, (cursor, y), word + " ", font)[2]
    return words


def split_local_word_boxes(draw: ImageDraw.ImageDraw, text: str, font: Any) -> list[dict[str, Any]]:
    words = split_word_boxes(draw, 0, 0, text, font)
    return words


def split_char_boxes(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, font: Any) -> list[dict[str, Any]]:
    chars: list[dict[str, Any]] = []
    cursor = x
    for index, char in enumerate(text):
        bbox = text_bbox(draw, (cursor, y), char, font)
        chars.append(
            {"id": f"char_{index:03d}", "text": char, "bbox_xyxy": list(bbox), "is_ethiopic": is_ethiopic_char(char),
             "unicode_block": ethiopic_block(char), "is_ethiopic_supplement": is_ethiopic_supplement_char(char), "is_diqala": is_diqala_char(char)}
        )
        cursor = bbox[2]
    return chars


def translate_boxes(items: list[dict[str, Any]], x: int, y: int) -> list[dict[str, Any]]:
    translated: list[dict[str, Any]] = []
    for item in items:
        copy = dict(item)
        x1, y1, x2, y2 = copy["bbox_xyxy"]
        copy["bbox_xyxy"] = [x1 + x, y1 + y, x2 + x, y2 + y]
        translated.append(copy)
    return translated


def avoid_reserved_regions(y: int, line_h: int, x0: int, x1: int, regions: list[dict[str, Any]]) -> int:
    adjusted = y
    changed = True
    pad = max(10, int(line_h * 0.8))
    effective_h = max(line_h, int(line_h * 2.25))
    while changed:
        changed = False
        line_box = [x0 - pad, adjusted - pad, x1 + pad, adjusted + effective_h + pad]
        for region in regions:
            if not region.get("text_flow_avoidance"):
                continue
            bx0, by0, bx1, by1 = region["bbox_xyxy"]
            reserve = [x0 - 10000, by0 - pad, x1 + 10000, by1 + pad]
            if not (line_box[2] <= reserve[0] or reserve[2] <= line_box[0] or line_box[3] <= reserve[1] or reserve[3] <= line_box[1]):
                adjusted = int(by1 + (2 * pad) + 4)
                changed = True
                break
    return adjusted


def fit_line_text(
    corpus: CorpusSampler,
    rng: random.Random,
    draw: ImageDraw.ImageDraw,
    font: Any,
    column_w: int,
    config: SyntheticPageConfig,
    language: str | None = None,
    paragraph_sample: callable | None = None,
    used_paragraph_titles: set[str] | None = None,
) -> tuple[str, str, str]:
    min_fill, max_fill = config.line_width_fill_range
    target_w = int(column_w * rng.uniform(min_fill, max_fill))
    text, language, source = paragraph_sample() if paragraph_sample else corpus.sample_line(rng, language=language, used_paragraph_titles=used_paragraph_titles)
    while text_bbox(draw, (0, 0), text, font)[2] < target_w:
        next_text, next_language, next_source = (
            paragraph_sample() if paragraph_sample else corpus.sample_line(rng, language=language, used_paragraph_titles=used_paragraph_titles)
        )
        candidate = f"{text} {next_text}"
        if text_bbox(draw, (0, 0), candidate, font)[2] > column_w * 0.98:
            break
        text = candidate
        if rng.random() < 0.35:
            language = next_language
        if next_source == "scriptural":
            source = next_source
    return text, language, source


def fit_parallel_text(
    corpus: CorpusSampler,
    rng: random.Random,
    draw: ImageDraw.ImageDraw,
    font: Any,
    column_w: int,
    config: SyntheticPageConfig,
    languages: tuple[str, str],
) -> tuple[tuple[str, str, str], tuple[str, str, str], str]:
    min_fill, max_fill = config.line_width_fill_range
    target_w = int(column_w * rng.uniform(min_fill, max_fill))
    left, right, relation = corpus.sample_parallel(rng, languages)
    while min(text_bbox(draw, (0, 0), left[0], font)[2], text_bbox(draw, (0, 0), right[0], font)[2]) < target_w:
        next_left, next_right, _ = corpus.sample_parallel(rng, languages)
        left_candidate = f"{left[0]} {next_left[0]}"
        right_candidate = f"{right[0]} {next_right[0]}"
        if max(text_bbox(draw, (0, 0), left_candidate, font)[2], text_bbox(draw, (0, 0), right_candidate, font)[2]) > column_w * 0.98:
            break
        left = (left_candidate, left[1], left[2])
        right = (right_candidate, right[1], right[2])
    return left, right, relation


def render_page(
    config: SyntheticPageConfig,
    corpus: CorpusSampler,
    sample_index: int,
    rng: random.Random,
) -> tuple[Image.Image, dict[str, Any]]:
    degradation = dict(config.degradation)
    degradation["char_erosion_probability"] = rng.uniform(0, float(degradation.get("char_erosion_probability", 0.0)))
    degradation["center_erosion_probability"] = rng.uniform(0, float(degradation.get("center_erosion_probability", 0.0)))
    degradation["grunge_texture_strength"] = rng.uniform(0, float(degradation.get("grunge_texture_strength", 0.0)))
    config = replace(config, degradation=degradation)
    font_paths = resolve_font_paths(config.font_paths)
    if not font_paths:
        raise FileNotFoundError("No Ethiopic-capable font found. Add font_paths to the synthetic config.")

    page_width, page_height, page_size_name = choose_page_dimensions(config, rng)
    supported_chars = filter_supported_chars({item for item in ETHIOPIC_SUPPLEMENT_CHAR_SET | DIQALA_CHAR_SET}, font_paths[0])
    coverage_supported = filter_supported_chars({item["char"] for item in iter_ethiopic_chars()} | DIQALA_CHAR_SET, font_paths[0])
    special_char_probability = float(config.source_mix.get("ethiopic_supplement_page_probability", 0.05))
    special_char_enabled = probability_hit_by_index(sample_index, config.seed, special_char_probability)
    coverage_lines, coverage_meta = build_coverage_lines(sample_index, config.seed, config.source_mix, coverage_supported)
    font_path = font_paths[0] if special_char_enabled or coverage_meta.get("enabled") else choose_page_font(font_paths, config, rng)
    font_size = choose_font_size(config, rng)
    render_font_size = max(24, int(font_size * rng.uniform(2.2, 3.4)))
    font = load_font(font_path, render_font_size)
    page_angle = rng.uniform(*config.page_rotation_degrees)
    column_count = choose_column_count(config, rng)
    language_plan = choose_language_plan(column_count, config, rng)
    paragraph_titles: list[str] = []
    page = apply_page_temperature(add_old_page_background(page_width, page_height, rng), config.page_color_temperature)
    margin_x = int(page_width * rng.uniform(0.12, 0.18))
    text_span = rng.uniform(*config.page_text_span_range)
    content_height = int(page_height * text_span)
    free_height = page_height - content_height
    top = int(free_height * rng.uniform(0.35, 0.65))
    bottom = page_height - top - content_height
    gutter = int(page_width * 0.07)
    usable_w = page_width - (margin_x * 2) - (gutter if column_count == 2 else 0)
    column_w = usable_w // column_count
    line_h = int(render_font_size * rng.uniform(1.18, 1.42))
    max_lines_per_col = max(1, content_height // line_h)
    max_total_lines = max_lines_per_col * column_count
    desired_lines = int(max_total_lines * rng.uniform(0.88, 1.0))
    line_count = max(config.line_count_range[0], min(config.line_count_range[1], desired_lines))
    label_lines: list[dict[str, Any]] = []
    line_index = 0
    measure = Image.new("RGB", (column_w, line_h * 2))
    measure_draw = ImageDraw.Draw(measure)
    paragraph_streams: dict[str, callable] = {}
    used_paragraph_titles: set[str] = set()
    special_char_rate = float(config.source_mix.get("ethiopic_supplement_insert_rate", 0.10))
    special_char_insertions: list[dict[str, Any]] = []
    text_area = [margin_x, top, page_width - margin_x, page_height - bottom]
    non_text_regions = apply_non_text_ornaments(page, rng, config, text_area, page_angle)
    if rng.random() < config.continuous_text_probability:
        paragraph_count = rng.randint(*config.paragraphs_per_page_range)
        for language in [item for item in language_plan["column_languages"] if item]:
            paragraph_streams[language], titles = corpus.make_paragraph_stream(rng, language, paragraph_count, used_paragraph_titles)
            paragraph_titles.extend(titles)

    def draw_label_line(
        line_text: str,
        language: str,
        source: str,
        column: int,
        y: int,
        pair_id: str | None = None,
        parallel_relation: str | None = None,
        word_color_plan: list[tuple[str, tuple[int, int, int]]] | None = None,
    ) -> None:
        nonlocal line_index
        line_text, inserted = inject_special_chars(line_text, rng, special_char_enabled, special_char_rate, supported_chars)
        x = margin_x + column * (column_w + gutter)
        line_angle = page_angle + rng.uniform(*config.line_rotation_jitter_degrees)
        temp = Image.new("RGBA", (column_w, line_h * 2), (0, 0, 0, 0))
        temp_draw = ImageDraw.Draw(temp)
        local_words = split_local_word_boxes(measure_draw, line_text, font)
        local_chars = split_char_boxes(measure_draw, 0, 0, line_text, font)
        if word_color_plan is None:
            word_color_plan = [choose_weighted_color(rng) for _ in local_words]
        for word_index, word in enumerate(local_words):
            family, rgb = word_color_plan[min(word_index, len(word_color_plan) - 1)]
            wx1, wy1, _, _ = word["bbox_xyxy"]
            temp_draw.text((int(wx1), int(wy1)), word["text"], font=font, fill=(*rgb, rng.randint(195, 255)))
        dominant_family, dominant_color = word_color_plan[0] if word_color_plan else choose_weighted_color(rng)
        char_defects = apply_char_erosion(temp, rng, config, local_chars)
        line_defects = apply_line_defects(temp, rng, config, dominant_color)
        line_defects.extend(char_defects)
        rotated = temp.rotate(line_angle, expand=True, resample=Image.Resampling.BICUBIC)
        page.paste(rotated, (x, y), rotated)
        line_bbox = (x, y, min(page_width, x + rotated.width), min(page_height, y + rotated.height))
        for defect in line_defects:
            lx1, ly1, lx2, ly2 = defect["local_bbox_xyxy"]
            defect["estimated_page_bbox_xyxy"] = [x + lx1, y + ly1, min(page_width, x + lx2), min(page_height, y + ly2)]
        words = translate_boxes(local_words, x, y)
        chars = translate_boxes(local_chars, x, y)
        for item in inserted:
            item["line_id"] = f"line_{line_index:04d}"
        special_char_insertions.extend(inserted)
        for word_index, word in enumerate(words):
            family, rgb = word_color_plan[min(word_index, len(word_color_plan) - 1)]
            word["color_family"] = family
            word["rgb"] = list(rgb)
            if pair_id is not None:
                word["semantic_color_group_id"] = f"{pair_id}_word_{word_index:03d}"
        label_lines.append(
            {
                "id": f"line_{line_index:04d}",
                "text": line_text,
                "language": language,
                "source": source,
                "language_mode": language_plan["mode"],
                "column_index": column,
                "parallel_pair_id": pair_id,
                "parallel_relation": parallel_relation,
                "bbox_xyxy": list(line_bbox),
                "rotation_degrees": round(line_angle, 4),
                "font_size_points": font_size,
                "render_font_size_px": render_font_size,
                "font_family": Path(font_path).stem,
                "color_family": dominant_family,
                "rgb": list(dominant_color),
                "defects": line_defects,
                "special_char_insertions": inserted,
                "words": words,
                "chars": chars,
            }
        )
        line_index += 1

    if language_plan.get("parallel_columns") and column_count == 2:
        y = top
        languages_pair = tuple(language_plan["column_languages"])  # type: ignore[arg-type]
        for row_index in range(max_lines_per_col):
            if line_index + 1 >= line_count:
                break
            y = avoid_reserved_regions(y, line_h, margin_x, page_width - margin_x, non_text_regions)
            if y + line_h > page_height - bottom:
                break
            if coverage_lines and row_index % 4 == 0:
                left = (coverage_lines.pop(0), languages_pair[0], "char_coverage")
                right_text = coverage_lines.pop(0) if coverage_lines else left[0]
                right = (right_text, languages_pair[1], "char_coverage")
                relation = "parallel_char_coverage"
            else:
                left, right, relation = fit_parallel_text(corpus, rng, measure_draw, font, column_w, config, languages_pair)
            pair_id = f"pair_{row_index:04d}"
            shared_plan = [choose_weighted_color(rng) for _ in range(max(len(left[0].split()), len(right[0].split()), 1))]
            draw_label_line(left[0], left[1], left[2], 0, y, pair_id, relation, shared_plan)
            draw_label_line(right[0], right[1], right[2], 1, y, pair_id, relation, shared_plan)
            y += line_h
    else:
        for column in range(column_count):
            y = top
            for _ in range(max_lines_per_col):
                if line_index >= line_count:
                    break
                col_x = margin_x + column * (column_w + gutter)
                y = avoid_reserved_regions(y, line_h, col_x, col_x + column_w, non_text_regions)
                if y + line_h > page_height - bottom:
                    break
                column_language = language_plan["column_languages"][column]
                if coverage_lines and (line_index % 4 == 0 or line_count - line_index <= len(coverage_lines)):
                    fallback_languages = [item for item in language_plan["column_languages"] if item] or ["amharic"]
                    line_text, language, source = coverage_lines.pop(0), column_language or rng.choice(fallback_languages), "char_coverage"
                else:
                    line_text, language, source = fit_line_text(
                        corpus,
                        rng,
                        measure_draw,
                        font,
                        column_w,
                        config,
                        column_language,
                        paragraph_streams.get(column_language),
                        used_paragraph_titles,
                    )
                draw_label_line(line_text, language, source, column, y)
                y += line_h
            if line_index >= line_count:
                break
    page_defects = apply_page_defects(page, rng, config, text_area)
    page, degradations = apply_degradations(page, rng, config.degradation)
    plain_text = "\n".join(line["text"] for line in label_lines)
    label = {
        "schema_version": "synthetic-page-label/v1",
        "generator": {"name": "stage1_synthetic_pages", "seed": config.seed, "sample_index": sample_index},
        "image": {"file_name": f"stage1_page_{sample_index:06d}.png", "width": page_width, "height": page_height, "dpi": config.dpi, "mode": "RGB"},
        "page": {
            "size_name": page_size_name,
            "rotation_degrees": round(page_angle, 4),
            "font_family": Path(font_path).stem,
            "font_size_points": font_size,
            "render_font_size_px": render_font_size,
            "line_count": len(label_lines),
            "columns": column_count,
            "column_mode": config.column_mode,
            "language_mode": language_plan["mode"],
            "page_language": language_plan.get("page_language"),
            "column_languages": language_plan["column_languages"],
            "text_span": round(text_span, 4),
            "text_area_bbox_xyxy": text_area,
            "background": {"family": "aged_parchment", "page_color_temperature": config.page_color_temperature},
            "degradations": [asdict(item) for item in degradations],
            "sampled_degradation_parameters": {
                "char_erosion_probability": degradation["char_erosion_probability"],
                "center_erosion_probability": degradation["center_erosion_probability"],
                "grunge_texture_strength": degradation["grunge_texture_strength"],
            },
            "continuous_text": {
                "enabled": bool(paragraph_streams),
                "paragraph_titles": sorted(set(paragraph_titles)),
                "paragraph_count": len(set(paragraph_titles)),
                "no_repeated_paragraphs_per_page": len(used_paragraph_titles) == len(set(used_paragraph_titles)),
            },
            "char_coverage": coverage_meta,
            "random_text_controls": {
                "random_meaningless_enabled": bool(config.source_mix.get("random_meaningless_enabled", True)),
                "random_meaningless_word_probability": float(config.source_mix.get("random_meaningless_word_probability", 0.0)),
                "random_meaningful_word_probability": float(config.source_mix.get("random_meaningful_word_probability", 0.0)),
                "random_paragraph_probability": float(config.source_mix.get("random_paragraph_probability", 0.0)),
            },
            "special_char_generation": {
                "enabled_for_page": special_char_enabled,
                "page_probability": special_char_probability,
                "insert_rate": special_char_rate,
                "inserted_count": len(special_char_insertions),
                "unicode_blocks": sorted({item["unicode_block"] for item in special_char_insertions if item["unicode_block"]}),
                "contains_ethiopic_supplement": any(item["is_ethiopic_supplement"] for item in special_char_insertions),
                "contains_diqala": any(item["is_diqala"] for item in special_char_insertions),
                "insertions": special_char_insertions,
            },
            "non_text_regions": non_text_regions,
            "defects": page_defects,
        },
        "text": {
            "plain": plain_text,
            "normalized": plain_text,
            "language_mix": sorted({line["language"] for line in label_lines}),
            "source_mix": sorted({line["source"] for line in label_lines}),
        },
        "lines": label_lines,
    }
    return page, label
