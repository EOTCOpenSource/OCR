"""Small seed corpora and text sampling utilities."""

from __future__ import annotations

import json
import random
from pathlib import Path

from eotc_ocr.synthetic_data.ethiopic import DIQALA_CHAR_SET, ETHIOPIC_SUPPLEMENT_CHAR_SET, iter_ethiopic_chars

RANDOM_GLYPHS = [item["char"] for item in iter_ethiopic_chars() if "SYLLABLE" in item["unicode_name"]]
SPECIAL_RANDOM_GLYPHS = sorted(ETHIOPIC_SUPPLEMENT_CHAR_SET | DIQALA_CHAR_SET)


class CorpusSampler:
    def __init__(self, corpus_path: str | Path, scriptural_probability: float = 0.5) -> None:
        self.corpus_path = Path(corpus_path)
        self.scriptural_probability = scriptural_probability
        self._data = json.loads(self.corpus_path.read_text(encoding="utf-8"))
        self._vocab = self._build_vocab()

    def _build_vocab(self) -> dict[str, list[str]]:
        vocab: dict[str, set[str]] = {"amharic": set(), "tigrinya": set(), "geez": set()}
        for key, values in self._data.items():
            for language in vocab:
                if key.startswith(language) and isinstance(values, list):
                    for value in values:
                        if isinstance(value, str):
                            vocab[language].update(word for word in value.split() if len(word) > 1)
        for row in self._data.get("long_paragraphs", []):
            language = row.get("language")
            if language in vocab:
                vocab[language].update(word for word in row.get("text", "").split() if len(word) > 1)
        return {key: sorted(value) for key, value in vocab.items()}

    def _probability(self, name: str) -> float:
        return max(0.0, min(1.0, float(getattr(self, name, 0.0))))

    def configure_random_text(self, meaningless: float, meaningful: float, paragraph: float) -> None:
        self.random_meaningless_probability = max(0.0, min(1.0, meaningless))
        self.random_meaningful_probability = max(0.0, min(1.0, meaningful))
        self.random_paragraph_probability = max(0.0, min(1.0, paragraph))

    def configure_from_source_mix(self, source_mix: dict) -> None:
        meaningless = float(source_mix.get("random_meaningless_word_probability", 0.0))
        if not bool(source_mix.get("random_meaningless_enabled", True)):
            meaningless = 0.0
        self.configure_random_text(
            meaningless,
            float(source_mix.get("random_meaningful_word_probability", 0.0)),
            float(source_mix.get("random_paragraph_probability", 0.0)),
        )

    def _random_meaningless_line(self, rng: random.Random, language: str) -> tuple[str, str, str]:
        word_count = rng.randint(3, 9)
        glyphs = RANDOM_GLYPHS + SPECIAL_RANDOM_GLYPHS
        words = ["".join(rng.choice(glyphs) for _ in range(rng.randint(2, 6))) for _ in range(word_count)]
        return " ".join(words), language, "random_meaningless_words"

    def _random_meaningful_line(self, rng: random.Random, language: str) -> tuple[str, str, str]:
        vocab = self._vocab.get(language) or self._vocab["amharic"]
        words = [rng.choice(vocab) for _ in range(rng.randint(4, 11))]
        return " ".join(words), language, "random_meaningful_words"

    def _random_paragraph_line(self, rng: random.Random, language: str, used_titles: set[str] | None = None) -> tuple[str, str, str]:
        used_titles = used_titles or set()
        rows = [row for row in self._data.get("long_paragraphs", []) if row.get("language") == language and row.get("title") not in used_titles]
        if not rows:
            return self._random_meaningful_line(rng, language)
        row = rng.choice(rows)
        used_titles.add(str(row.get("title", "")))
        words = row.get("text", "").split()
        if len(words) < 8:
            return self._random_meaningful_line(rng, language)
        start = rng.randint(0, max(0, len(words) - 8))
        stop = min(len(words), start + rng.randint(6, 14))
        return " ".join(words[start:stop]), language, "random_paragraph_chunk"

    def sample_line(
        self,
        rng: random.Random,
        language: str | None = None,
        source: str | None = None,
        used_paragraph_titles: set[str] | None = None,
    ) -> tuple[str, str, str]:
        source = source or ("scriptural" if rng.random() < self.scriptural_probability else "general")
        language = language or rng.choice(["amharic", "tigrinya", "geez"])
        roll = rng.random()
        meaningless = self._probability("random_meaningless_probability")
        meaningful = self._probability("random_meaningful_probability")
        paragraph = self._probability("random_paragraph_probability")
        if roll < meaningless:
            return self._random_meaningless_line(rng, language)
        if roll < meaningless + meaningful:
            return self._random_meaningful_line(rng, language)
        if roll < meaningless + meaningful + paragraph:
            return self._random_paragraph_line(rng, language, used_paragraph_titles)
        key = f"{language}_{source}"
        sentence = rng.choice(self._data[key])
        words = sentence.split()
        if len(words) <= 3:
            return sentence, language, source
        start = rng.randint(0, max(0, len(words) - 3))
        stop = rng.randint(start + 3, len(words))
        return " ".join(words[start:stop]), language, source

    def sample_lines(self, rng: random.Random, count: int) -> list[tuple[str, str, str]]:
        return [self.sample_line(rng) for _ in range(count)]

    def sample_parallel(self, rng: random.Random, languages: tuple[str, str]) -> tuple[tuple[str, str, str], tuple[str, str, str], str]:
        roll = rng.random()
        meaningless = self._probability("random_meaningless_probability")
        meaningful = self._probability("random_meaningful_probability")
        paragraph = self._probability("random_paragraph_probability")
        if roll < meaningless:
            return self._random_meaningless_line(rng, languages[0]), self._random_meaningless_line(rng, languages[1]), "parallel_random_meaningless"
        if roll < meaningless + meaningful:
            return self._random_meaningful_line(rng, languages[0]), self._random_meaningful_line(rng, languages[1]), "parallel_random_meaningful"
        if roll < meaningless + meaningful + paragraph:
            return self._random_meaningful_line(rng, languages[0]), self._random_meaningful_line(rng, languages[1]), "parallel_random_meaningful"
        source = "scriptural" if rng.random() < self.scriptural_probability else "general"
        row = rng.choice(self._data[f"parallel_{source}"])
        return (row[languages[0]], languages[0], source), (row[languages[1]], languages[1], source), "parallel_translation"

    def make_paragraph_stream(
        self,
        rng: random.Random,
        language: str,
        paragraph_count: int,
        used_titles: set[str] | None = None,
    ) -> tuple[callable, list[str]]:
        used_titles = used_titles or set()
        rows = [row for row in self._data.get("long_paragraphs", []) if row["language"] == language and row.get("title") not in used_titles]
        religious_rows = [row for row in rows if row.get("source") != "tigrinya_large_text_mit"]
        if religious_rows and rng.random() < self.scriptural_probability:
            rows = religious_rows
        selected = rng.sample(rows, k=min(max(1, paragraph_count), len(rows))) if rows else []
        used_titles.update(str(row.get("title", "")) for row in selected)
        words = " ".join(row["text"] for row in selected).split()
        titles = [row["title"] for row in selected]
        sources = sorted({str(row.get("source", "continuous_paragraph")) for row in selected})
        source_name = sources[0] if len(sources) == 1 else "continuous_mixed_religious"
        cursor = {"index": 0}

        def sample() -> tuple[str, str, str]:
            if not words:
                return self.sample_line(rng, language=language)
            take = rng.randint(5, 12)
            start = cursor["index"]
            stop = min(len(words), start + take)
            if start >= len(words):
                cursor["index"] = 0
                start, stop = 0, min(len(words), take)
            cursor["index"] = stop
            return " ".join(words[start:stop]), language, source_name

        return sample, titles
