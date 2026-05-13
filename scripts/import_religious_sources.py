"""Import open Ethiopic religious/text corpora for offline synthetic generation."""

from __future__ import annotations

import json
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "synthetic" / "corpora"
SEED_PATH = CORPUS_DIR / "stage1_seed_texts.json"
FULL_PATH = CORPUS_DIR / "full_religious_sources.json"
TMP_ROOT = Path(tempfile.gettempdir()) / "eotc-ocr-corpus-sources"

EOTC_STORE = "https://github.com/EOTCOpenSource/store.git"
EOTC_BIBLE = "https://github.com/EOTCOpenSource/80-weahadu.git"
TIGRINYA_JSONL = "https://huggingface.co/datasets/mewaeltsegay/TigrinyaLargeText/resolve/main/TigrinyaLargeTextDataset.jsonl"


def repair_text(value: Any) -> Any:
    if isinstance(value, str):
        if sum("\u1200" <= ch <= "\u137f" for ch in value) > 0:
            return value
        try:
            repaired = value.encode("cp1252").decode("utf-8")
        except UnicodeError:
            return value
        return repaired if sum("\u1200" <= ch <= "\u137f" for ch in repaired) > 0 else value
    if isinstance(value, list):
        return [repair_text(item) for item in value]
    if isinstance(value, dict):
        return {key: repair_text(item) for key, item in value.items()}
    return value


def ensure_repo(url: str, name: str) -> Path:
    target = TMP_ROOT / name
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--depth", "1", url, str(target)], check=True)
    return target


def read_json(path: Path) -> Any:
    return repair_text(json.loads(path.read_text(encoding="utf-8-sig")))


def collect_bible(repo: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    books: list[dict[str, Any]] = []
    paragraphs: list[dict[str, str]] = []
    for path in sorted((repo / "data" / "am").glob("*.json")):
        book = read_json(path)
        books.append(book)
        for chapter in book.get("chapters", []):
            for section in chapter.get("sections", []):
                verses = [verse.get("text", "") for verse in section.get("verses", []) if verse.get("text")]
                text = " ".join(verses)
                if len(text.split()) >= 18:
                    paragraphs.append(
                        {
                            "source": "bible_eotc_80_weahadu",
                            "language": "amharic",
                            "title": f"{book.get('book_name_en', path.stem)} {chapter.get('chapter')} {section.get('title', '')}".strip(),
                            "text": text,
                        }
                    )
    return books, paragraphs


def collect_prayers(repo: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    prayers: list[dict[str, Any]] = []
    paragraphs: list[dict[str, str]] = []
    base = repo / "prayers" / "wudasie-maryam"
    for path in sorted(base.glob("*/*.json")):
        if path.name == "index.json":
            continue
        language = {"am": "amharic", "geez": "geez", "en": "english"}.get(path.parent.name, path.parent.name)
        item = read_json(path)
        prayers.append({"language": language, "file": str(path.relative_to(repo)), "data": item})
        content = item.get("content", {})
        text = " ".join(str(value) for _, value in sorted(content.items()))
        if language in {"amharic", "geez"} and len(text.split()) >= 18:
            paragraphs.append({"source": "wudasie_maryam_eotc_store", "language": language, "title": item.get("title", path.stem), "text": text})
    return prayers, paragraphs


def collect_tigrinya(limit_bytes: int = 900_000) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    req = urllib.request.Request(TIGRINYA_JSONL, headers={"Range": f"bytes=0-{limit_bytes}", "User-Agent": "Codex"})
    with urllib.request.urlopen(req, timeout=60) as response:
        raw = response.read().decode("utf-8", errors="ignore")
    rows: list[dict[str, str]] = []
    paragraphs: list[dict[str, str]] = []
    for line in raw.splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        title = str(row.get("title", "tigrinya_external")).strip()
        text = str(row.get("content", "")).strip()
        if len(text.split()) < 18:
            continue
        rows.append({"title": title, "text": text})
        paragraphs.append({"source": "tigrinya_large_text_mit", "language": "tigrinya", "title": title, "text": text})
        if len(rows) >= 120:
            break
    return rows, paragraphs


def split_sentences(text: str, limit: int = 180) -> list[str]:
    chunks: list[str] = []
    for piece in text.replace("።", "።\n").replace("፧", "፧\n").splitlines():
        cleaned = " ".join(piece.split())
        if 8 <= len(cleaned) <= limit:
            chunks.append(cleaned)
    return chunks


def extend_seed(seed: dict[str, Any], paragraphs: list[dict[str, str]]) -> dict[str, Any]:
    seed = repair_text(seed)
    seed.setdefault("long_paragraphs", [])
    seen = {(row.get("language"), row.get("title")) for row in seed["long_paragraphs"]}
    for row in paragraphs:
        key = (row["language"], row["title"])
        if key not in seen:
            seed["long_paragraphs"].append(row)
            seen.add(key)
        list_key = f"{row['language']}_scriptural" if row["source"] != "tigrinya_large_text_mit" else "tigrinya_general"
        seed.setdefault(list_key, [])
        seed[list_key].extend(split_sentences(row["text"])[:8])
    for key, values in list(seed.items()):
        if isinstance(values, list) and key != "long_paragraphs" and all(isinstance(value, str) for value in values):
            unique = list(dict.fromkeys(values))
            seed[key] = unique[:3000]
    return seed


def main() -> None:
    store = ensure_repo(EOTC_STORE, "store")
    bible = ensure_repo(EOTC_BIBLE, "80-weahadu")
    bible_books, bible_paragraphs = collect_bible(bible)
    prayers, prayer_paragraphs = collect_prayers(store)
    tigrinya_rows, tigrinya_paragraphs = collect_tigrinya()
    seed = extend_seed(json.loads(SEED_PATH.read_text(encoding="utf-8-sig")), bible_paragraphs + prayer_paragraphs + tigrinya_paragraphs)
    payload = {
        "metadata": {
            "sources": [
                {"name": "EOTCOpenSource/store", "url": "https://github.com/EOTCOpenSource/store", "kind": "wudasie_maryam_json"},
                {"name": "EOTCOpenSource/80-weahadu", "url": "https://github.com/EOTCOpenSource/80-weahadu", "kind": "amharic_81_book_bible_json"},
                {"name": "mewaeltsegay/TigrinyaLargeText", "url": "https://huggingface.co/datasets/mewaeltsegay/TigrinyaLargeText", "kind": "mit_tigrinya_text_subset"},
            ]
        },
        "bible_amharic_81_books": bible_books,
        "prayers": prayers,
        "tigrinya_external_samples": tigrinya_rows,
    }
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    SEED_PATH.write_text(json.dumps(seed, ensure_ascii=False, indent=2), encoding="utf-8")
    FULL_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"seed_long_paragraphs={len(seed['long_paragraphs'])}")
    print(f"bible_books={len(bible_books)} prayers={len(prayers)} tigrinya_samples={len(tigrinya_rows)}")


if __name__ == "__main__":
    main()
