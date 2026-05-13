"""Export Ethiopic Unicode inventory for classifier targets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eotc_ocr.synthetic_data.ethiopic import iter_ethiopic_chars


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Ethiopic Unicode character inventory.")
    parser.add_argument("--output", default="synthetic/symbol_sets/ethiopic_inventory.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(iter_ethiopic_chars(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"symbols={len(iter_ethiopic_chars())} output={output}")


if __name__ == "__main__":
    main()
