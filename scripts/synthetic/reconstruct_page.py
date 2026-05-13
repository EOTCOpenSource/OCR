"""Reconstruct a synthetic OCR page from its JSON label."""

from __future__ import annotations

import argparse

from eotc_ocr.synthetic_data.reconstruct import reconstruct_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Reconstruct a synthetic OCR image from a JSON label.")
    parser.add_argument("label_json", help="Input label JSON path.")
    parser.add_argument("--output", default=None, help="Output PNG path.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = reconstruct_file(args.label_json, args.output)
    print(f"reconstructed={output}")


if __name__ == "__main__":
    main()
