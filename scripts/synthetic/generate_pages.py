"""Generate stage-1 synthetic Ethiopic OCR pages."""

from __future__ import annotations

import argparse
import random
import shutil
from pathlib import Path

from eotc_ocr.synthetic_data.config import load_config
from eotc_ocr.synthetic_data.corpora import CorpusSampler
from eotc_ocr.synthetic_data.export.manifest import append_manifest, write_json
from eotc_ocr.synthetic_data.render.pages import render_page


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate CPU-friendly synthetic Ethiopic OCR pages.")
    parser.add_argument("--config", default="configs/synthetic/stage1_pages.json", help="Synthetic config JSON path.")
    parser.add_argument("--count", type=int, default=None, help="Override image_count from config.")
    parser.add_argument("--clean-manifest", action="store_true", help="Remove existing manifest before appending.")
    parser.add_argument("--clean-output", action="store_true", help="Remove the configured output folder before generation.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    count = args.count if args.count is not None else config.image_count
    rng = random.Random(config.seed)
    corpus = CorpusSampler(
        Path("synthetic/corpora/stage1_seed_texts.json"),
        scriptural_probability=float(config.source_mix.get("scriptural_probability", 0.5)),
    )
    corpus.configure_from_source_mix(config.source_mix)
    label_dir = config.output_dir / "labels"
    image_dir = config.output_dir / "images"
    if args.clean_output and config.output_dir.exists():
        resolved = config.output_dir.resolve()
        if "synthetic" not in str(resolved).lower():
            raise ValueError(f"Refusing to clean non-synthetic output folder: {resolved}")
        shutil.rmtree(resolved)
    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    if args.clean_manifest and config.manifest_path.exists():
        config.manifest_path.unlink()
    for sample_index in range(count):
        image, label = render_page(config, corpus, sample_index, rng)
        image_path = image_dir / label["image"]["file_name"]
        label_path = label_dir / f"{Path(label['image']['file_name']).stem}.json"
        image.save(image_path, dpi=(config.dpi, config.dpi))
        write_json(label_path, label)
        append_manifest(
            config.manifest_path,
            {
                "image_path": str(image_path.as_posix()),
                "label_path": str(label_path.as_posix()),
                "line_count": label["page"]["line_count"],
                "font_size_points": label["page"]["font_size_points"],
                "rotation_degrees": label["page"]["rotation_degrees"],
                "columns": label["page"]["columns"],
                "language_mix": label["text"]["language_mix"],
                "source_mix": label["text"]["source_mix"],
                "char_coverage": label["page"].get("char_coverage", {}).get("enabled", False),
                "non_text_region_count": len(label["page"].get("non_text_regions", [])),
            },
        )
    print(f"generated={count} output_dir={config.output_dir} manifest={config.manifest_path}")


if __name__ == "__main__":
    main()
