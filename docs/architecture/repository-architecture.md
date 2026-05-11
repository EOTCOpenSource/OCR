# Repository Architecture Proposal

This document proposes the initial repository architecture for the Ethiopian Orthodox OCR project.

It is designed around patterns used successfully in mature OCR projects such as Tesseract, PaddleOCR, MMOCR, docTR, and OCRmyPDF, while adapting them to the needs of this project:

- Python-first implementation
- synthetic-first training bootstrap
- later fine-tuning on real manuscript data
- strong separation between data, training, inference, and apps
- contributor-friendly code organization from the beginning

## Guiding Rules

- Keep reusable logic in `src/`, not in notebooks or scripts.
- Keep `README.md` as the mission and project guide.
- Keep each non-generated source file below 1000 lines whenever possible.
- Review any file that grows beyond 600-700 lines and split it before it becomes hard to maintain.
- Split modules by responsibility, not by convenience.
- Treat `synthetic pretraining`, `real fine-tuning`, and `real-only evaluation` as separate pipeline stages.
- Never mix benchmark data into training data.
- Keep apps thin. Business and ML logic should live in domain modules and pipelines.
- Keep dataset manifests and experiment configs versioned and reproducible.

## Proposed Folder Structure

```text
OCR/
  .github/
    workflows/
  apps/
    api/
    cli/
    labeling/
  configs/
    base/
    data/
    synthetic/
    model/
    train/
    fine_tune/
    eval/
    infer/
  data_contracts/
  datasets/
    manifests/
    raw/
      synthetic/
      real/
    interim/
      synthetic/
      real/
    processed/
      synthetic/
      real/
      hybrid/
    benchmarks/
      real_only/
    external/
  docs/
    adr/
    architecture/
    dataset/
    research/
    contribution/
  notebooks/
  scripts/
    bootstrap/
    synthetic/
    data/
    train/
    fine_tune/
    eval/
    release/
  synthetic/
    corpora/
    fonts/
    backgrounds/
    textures/
    templates/
    symbol_sets/
    degradations/
    generators/
    manifests/
  src/
    eotc_ocr/
      core/
      utils/
      storage/
      ingest/
      synthetic_data/
        render/
        augment/
        export/
        validate/
      preprocess/
      layout/
      recognition/
        printed_text/
        handwritten_text/
        chant_symbols/
        shared/
      postprocess/
      annotation/
      pipelines/
        synthetic_pretrain/
        real_finetune/
        batch_infer/
        evaluation/
      evaluation/
        metrics/
        benchmarks/
        error_analysis/
  tests/
    unit/
    integration/
    e2e/
    fixtures/
  assets/
  pyproject.toml
  README.md
  LICENSE
  .pre-commit-config.yaml
  .gitignore
```

## Dependency Boundaries

- `apps/*` may depend on `src/eotc_ocr/pipelines/*`
- `pipelines/*` may depend on domain modules under `src/eotc_ocr/*`
- domain modules must not depend on `apps/*`
- `scripts/*` should be thin operational entrypoints only
- notebooks are for exploration, not production logic

## Training Direction

The default model-development path should be:

1. Generate synthetic corpora with controlled layouts, symbols, degradations, and labels.
2. Pretrain recognition and layout components on synthetic data.
3. Fine-tune selected models on curated real manuscript data.
4. Evaluate on a real-only benchmark set.
5. Feed failure cases into annotation and dataset expansion loops.

## Dataset Discipline

- Maintain separate manifests for `synthetic`, `real`, and `hybrid` datasets.
- Track data origin, generator version, label confidence, and preprocessing history.
- Keep benchmark sets immutable once adopted for evaluation.
- Keep rights, provenance, and church/archive metadata attached to samples where possible.

## Code Organization Guardrails

- If a file mixes IO, model definition, training flow, and CLI logic, split it.
- If a feature needs a new service boundary, prefer a new module over growing a single file.
- Put shared abstractions in `core/` or `shared/`, not in app entrypoints.
- Keep configuration in `configs/`, not hardcoded inside training code.

## Suggested First Implementation Order

1. `pyproject.toml`, linting, tests, and CI
2. `src/eotc_ocr/core/`, `configs/`, and dataset manifests
3. `synthetic/` assets and `synthetic_data/` generation pipeline
4. baseline preprocessing and recognition pipeline
5. fine-tuning and real-only benchmark pipeline
6. CLI
7. API
8. labeling workflow
