"""Config loading for synthetic data generation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SyntheticPageConfig:
    seed: int
    output_dir: Path
    manifest_path: Path
    image_count: int
    page_width: int
    page_height: int
    page_color_temperature: int
    random_page_size_enabled: bool
    page_size_presets: list[dict[str, Any]]
    dpi: int
    font_paths: list[Path]
    dominant_font_probability: float
    font_size_points: list[int]
    preferred_font_size_points: list[int]
    preferred_font_probability: float
    line_count_range: tuple[int, int]
    page_text_span_range: tuple[float, float]
    line_width_fill_range: tuple[float, float]
    continuous_text_probability: float
    paragraphs_per_page_range: tuple[int, int]
    column_mode: str
    columns: list[int]
    page_rotation_degrees: tuple[float, float]
    line_rotation_jitter_degrees: tuple[float, float]
    source_mix: dict[str, Any]
    degradation: dict[str, Any]


def load_config(path: str | Path) -> SyntheticPageConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return SyntheticPageConfig(
        seed=int(data["seed"]),
        output_dir=Path(data["output_dir"]),
        manifest_path=Path(data["manifest_path"]),
        image_count=int(data["image_count"]),
        page_width=int(data["page_width"]),
        page_height=int(data["page_height"]),
        page_color_temperature=int(data.get("page_color_temperature", 58)),
        random_page_size_enabled=bool(data.get("random_page_size_enabled", False)),
        page_size_presets=[dict(item) for item in data.get("page_size_presets", [])],
        dpi=int(data["dpi"]),
        font_paths=[Path(value) for value in data.get("font_paths", [])],
        dominant_font_probability=float(data.get("dominant_font_probability", 0.5)),
        font_size_points=[int(value) for value in data["font_size_points"]],
        preferred_font_size_points=[int(value) for value in data["preferred_font_size_points"]],
        preferred_font_probability=float(data["preferred_font_probability"]),
        line_count_range=(int(data["line_count_range"][0]), int(data["line_count_range"][1])),
        page_text_span_range=(float(data["page_text_span_range"][0]), float(data["page_text_span_range"][1])),
        line_width_fill_range=(float(data["line_width_fill_range"][0]), float(data["line_width_fill_range"][1])),
        continuous_text_probability=float(data.get("continuous_text_probability", 0.0)),
        paragraphs_per_page_range=(int(data.get("paragraphs_per_page_range", [1, 1])[0]), int(data.get("paragraphs_per_page_range", [1, 1])[1])),
        column_mode=str(data.get("column_mode", "random_1_or_2")),
        columns=[int(value) for value in data["columns"]],
        page_rotation_degrees=(float(data["page_rotation_degrees"][0]), float(data["page_rotation_degrees"][1])),
        line_rotation_jitter_degrees=(
            float(data["line_rotation_jitter_degrees"][0]),
            float(data["line_rotation_jitter_degrees"][1]),
        ),
        source_mix=dict(data["source_mix"]),
        degradation=dict(data["degradation"]),
    )
