from eotc_ocr.synthetic_data.ethiopic import (
    ETHIOPIC_RANGES,
    ETHIOPIC_SUPPLEMENT_CHAR_SET,
    is_diqala_char,
    is_ethiopic_char,
    is_ethiopic_supplement_char,
    iter_ethiopic_chars,
)


def test_ethiopic_supplement_starts_at_1380() -> None:
    assert ("ethiopic_supplement", 0x1380, 0x139F) in ETHIOPIC_RANGES


def test_ethiopic_chars_include_amharic_and_geez_samples() -> None:
    chars = {item["char"] for item in iter_ethiopic_chars()}
    assert "\u1200" in chars
    assert "\u1369" in chars
    assert is_ethiopic_char("\u121b")


def test_supplement_and_diqala_helpers() -> None:
    assert "\u1380" in ETHIOPIC_SUPPLEMENT_CHAR_SET
    assert is_ethiopic_supplement_char("\u1380")
    assert is_diqala_char("\u12b3")
