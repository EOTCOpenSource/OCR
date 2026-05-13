# Stage 1 Synthetic Ethiopic Page Data

This stage bootstraps offline OCR training with generated book-like Ethiopic pages.
It is CPU-friendly and uses local fonts, currently defaulting to Nyala on Windows.

## Generate

```powershell
.\.venv\Scripts\python.exe scripts\synthetic\generate_pages.py --config configs\synthetic\stage1_pages.json
```

Use `--count N` for a small smoke run.

## Labels

Each generated page writes:

- one PNG page image
- one JSON label with page, line, word, and character targets
- one JSONL manifest record

The label is structured for future mixture-of-experts training:

- page classification: background, font family, font size, columns, degradation, page rotation
- line recognition: text, line box, line angle, language, source
- word recognition: word text, word box, color family
- character cognition: character text, codepoint coverage, Ethiopic membership

The configured color distribution is black 65%, gray 20%, red 10%, and remaining sepia or blue-black.
The configured text source mix samples scriptural seed text 50% of the time across Amharic, Tigrinya, and Ge'ez.
Each generated page randomly uses one or two columns, and the text area is sampled to cover 70-90% of the page height.
Page size can be sampled from pocket, A6, A5, A4, and A3 presets.
Labels also record simulated defects: cropped scan cuts, line-edge cuts, partial line fade patches, and center erosion patches with explicit bounding boxes.
Character erosion, page erosion, and grunge strength are sampled per page from zero up to the user-selected maximum and written into `sampled_degradation_parameters`.
Continuous source mode uses a small number of selected long source paragraphs per page so the page reads like one coherent prayer, Bible section, or book passage. The selected paragraph titles are written to `page.continuous_text`.
Language generation modes are `single_per_page`, `mixed_per_line`, and `mixed_per_column`.
The default is `mixed_per_column`, where two-column pages use two different languages with aligned parallel rows.
In paired-column mode, corresponding word positions share the same RGB and `semantic_color_group_id` across both languages.
Column layout modes are `random_1_or_2`, `one_column_single_language`, and `two_columns`.
The one-column mode forces one randomly selected language across the full page.
Each page uses one font. The default font policy gives the bundled Ethiopic font 50% dominance and randomly selects from available Ethiopic fonts for the rest.

## Local Apps

Build the standalone Windows tools:

```bat
scripts\build_windows_apps.bat
```

Then launch:

```bat
Generate_OCR_Dataset.bat
Reconstruct_OCR_JSON.bat
```

## Unicode Coverage

The synthetic Unicode helper includes Ethiopic U+1200-U+137F, Ethiopic Supplement U+1380-U+139F, Ethiopic Extended, Ethiopic Extended-A, and Ethiopic Extended-B.

Export the classifier inventory with:

```powershell
.\.venv\Scripts\python.exe scripts\synthetic\export_ethiopic_inventory.py
```
