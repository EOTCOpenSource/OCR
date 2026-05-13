"""Qt GUI for generating synthetic Ethiopic OCR pages."""

from __future__ import annotations

import random
import sys
from io import BytesIO
from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QWidget,
)
from PySide6.QtCore import Qt

from eotc_ocr.synthetic_data.config import SyntheticPageConfig
from eotc_ocr.synthetic_data.corpora import CorpusSampler
from eotc_ocr.synthetic_data.export.manifest import append_manifest, write_json
from eotc_ocr.synthetic_data.render.pages import render_page
from eotc_ocr.utils.resources import resource_path


class LabeledSlider(QWidget):
    def __init__(self, label: str, min_value: int, max_value: int, value: int) -> None:
        super().__init__()
        self.label = QLabel()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(min_value, max_value)
        self.slider.setValue(value)
        self.slider.valueChanged.connect(self._sync_label)
        layout = QFormLayout(self)
        layout.addRow(self.label, self.slider)
        self._name = label
        self._sync_label(value)

    def _sync_label(self, value: int) -> None:
        self.label.setText(f"{self._name}: {value}")

    def value(self) -> int:
        return int(self.slider.value())


class GenerateWorker(QThread):
    progress = Signal(str)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, config: SyntheticPageConfig) -> None:
        super().__init__()
        self.config = config

    def run(self) -> None:
        try:
            rng = random.Random(self.config.seed)
            corpus = CorpusSampler(
                resource_path("synthetic/corpora/stage1_seed_texts.json"),
                scriptural_probability=float(self.config.source_mix.get("scriptural_probability", 0.5)),
            )
            corpus.configure_from_source_mix(self.config.source_mix)
            image_dir = self.config.output_dir / "images"
            label_dir = self.config.output_dir / "labels"
            image_dir.mkdir(parents=True, exist_ok=True)
            label_dir.mkdir(parents=True, exist_ok=True)
            if self.config.manifest_path.exists():
                self.config.manifest_path.unlink()
            for sample_index in range(self.config.image_count):
                self.progress.emit(f"Generating {sample_index + 1}/{self.config.image_count}")
                image, label = render_page(self.config, corpus, sample_index, rng)
                image_path = image_dir / label["image"]["file_name"]
                label_path = label_dir / f"{Path(label['image']['file_name']).stem}.json"
                image.save(image_path, dpi=(self.config.dpi, self.config.dpi))
                write_json(label_path, label)
                append_manifest(
                    self.config.manifest_path,
                    {"image_path": str(image_path), "label_path": str(label_path), "line_count": label["page"]["line_count"]},
                )
            self.done.emit(str(self.config.output_dir))
        except Exception as exc:
            self.failed.emit(str(exc))


class PreviewWorker(QThread):
    done = Signal(bytes)
    failed = Signal(str)

    def __init__(self, config: SyntheticPageConfig) -> None:
        super().__init__()
        self.config = config

    def run(self) -> None:
        try:
            rng = random.Random(self.config.seed)
            corpus = CorpusSampler(resource_path("synthetic/corpora/stage1_seed_texts.json"), scriptural_probability=float(self.config.source_mix.get("scriptural_probability", 0.5)))
            corpus.configure_from_source_mix(self.config.source_mix)
            image, _ = render_page(self.config, corpus, 0, rng)
            image.thumbnail((900, 1200))
            buffer = BytesIO()
            image.save(buffer, "PNG")
            self.done.emit(buffer.getvalue())
        except Exception as exc:
            self.failed.emit(str(exc))


class GeneratorWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("EOTC OCR Synthetic Generator")
        self.resize(820, 560)
        self.worker: GenerateWorker | None = None
        self.output = QLineEdit(str(Path.cwd() / "generated_synthetic_pages"))
        self.status = QLabel("Ready")
        self.sliders: dict[str, LabeledSlider] = {}
        self.language_mode = QComboBox()
        self.column_mode = QComboBox()
        self.meaningless_enabled = QCheckBox("Enable meaningless words")
        self.meaningless_enabled.setChecked(True)
        self.preview_label = QLabel()
        self.preview_pixmap: QPixmap | None = None
        self.preview_worker: PreviewWorker | None = None
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self._render_preview)
        self._build()

    def _add_slider(self, layout: QGridLayout, row: int, col: int, key: str, label: str, min_value: int, max_value: int, value: int) -> None:
        slider = LabeledSlider(label, min_value, max_value, value)
        layout.addWidget(slider, row, col)
        self.sliders[key] = slider

    def _build(self) -> None:
        layout = QGridLayout(self)
        output_row = QHBoxLayout()
        choose = QPushButton("Output")
        choose.clicked.connect(self._choose_output)
        output_row.addWidget(self.output)
        output_row.addWidget(choose)
        layout.addLayout(output_row, 0, 0, 1, 2)
        self._add_slider(layout, 1, 0, "count", "Images", 1, 1000, 12)
        self._add_slider(layout, 2, 0, "seed", "Seed", 1, 999999, 1337)
        self._add_slider(layout, 3, 0, "width", "Page width", 800, 2400, 1240)
        self._add_slider(layout, 4, 0, "height", "Page height", 1000, 3400, 1760)
        self._add_slider(layout, 5, 0, "min_lines", "Minimum lines", 4, 90, 14)
        self._add_slider(layout, 6, 0, "max_lines", "Maximum lines", 8, 260, 180)
        self._add_slider(layout, 7, 0, "font_dominance", "Dominant font %", 0, 100, 50)
        self._add_slider(layout, 8, 0, "char_erosion", "Character erosion %", 0, 80, 8)
        self._add_slider(layout, 9, 0, "page_erosion", "Page erosion %", 0, 100, 32)
        self._add_slider(layout, 10, 0, "continuity", "Continuous source %", 0, 100, 65)
        self._add_slider(layout, 11, 0, "paragraphs", "Paragraphs per page", 1, 8, 3)
        self._add_slider(layout, 12, 0, "random_meaningless", "Meaningless random words %", 0, 100, 8)
        self._add_slider(layout, 13, 0, "random_meaningful", "Meaningful random words %", 0, 100, 12)
        self._add_slider(layout, 14, 0, "random_paragraph", "Random paragraph chunks %", 0, 100, 18)
        layout.addWidget(self.meaningless_enabled, 15, 0)
        self._add_slider(layout, 16, 0, "supplement_pages", "Supplement/diqala pages %", 0, 30, 5)
        self._add_slider(layout, 17, 0, "ornament_pages", "Non-text art pages %", 0, 100, 35)
        self._add_slider(layout, 18, 0, "coverage_pages", "Char coverage pages %", 0, 100, 55)
        self._add_slider(layout, 19, 0, "coverage_chars", "Coverage chars/page", 8, 96, 36)
        self._add_slider(layout, 1, 1, "span_min", "Min page text span %", 50, 95, 70)
        self._add_slider(layout, 2, 1, "span_max", "Max page text span %", 55, 98, 90)
        self._add_slider(layout, 3, 1, "angle", "Max page angle degrees", 0, 20, 5)
        self._add_slider(layout, 4, 1, "font_min", "Min font points", 8, 32, 12)
        self._add_slider(layout, 5, 1, "font_max", "Max font points", 10, 48, 28)
        self._add_slider(layout, 6, 1, "scriptural", "Scriptural source %", 0, 100, 50)
        self._add_slider(layout, 7, 1, "page_warmth", "Page warmth", 0, 100, 58)
        self._add_slider(layout, 8, 1, "grunge", "Old-page grunge %", 0, 100, 45)
        self.language_mode.addItems(["mixed_per_column", "mixed_per_line", "single_per_page"])
        layout.addWidget(QLabel("Language mode"), 9, 1)
        layout.addWidget(self.language_mode, 10, 1)
        self.column_mode.addItems(["random_1_or_2", "one_column_single_language", "two_columns"])
        layout.addWidget(QLabel("Column mode"), 11, 1)
        layout.addWidget(self.column_mode, 12, 1)
        self._add_slider(layout, 13, 1, "preview_zoom", "Preview zoom %", 25, 300, 75)
        self.preview_label.setMinimumSize(260, 360)
        self.preview_label.setText("Preview")
        self.preview_label.setScaledContents(False)
        preview_area = QScrollArea()
        preview_area.setWidgetResizable(True)
        preview_area.setWidget(self.preview_label)
        layout.addWidget(QLabel("Sample preview"), 1, 2)
        layout.addWidget(preview_area, 2, 2, 18, 1)
        generate = QPushButton("Generate")
        generate.clicked.connect(self._start)
        layout.addWidget(generate, 20, 0, 1, 2)
        layout.addWidget(self.status, 21, 0, 1, 3)
        for slider in self.sliders.values():
            slider.slider.valueChanged.connect(self._schedule_preview)
        self.language_mode.currentIndexChanged.connect(self._schedule_preview)
        self.column_mode.currentIndexChanged.connect(self._schedule_preview)
        self.meaningless_enabled.stateChanged.connect(self._schedule_preview)
        self._schedule_preview()

    def _choose_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose output folder", self.output.text())
        if path:
            self.output.setText(path)

    def _config(self) -> SyntheticPageConfig:
        min_lines = min(self.sliders["min_lines"].value(), self.sliders["max_lines"].value())
        max_lines = max(self.sliders["min_lines"].value(), self.sliders["max_lines"].value())
        min_font = min(self.sliders["font_min"].value(), self.sliders["font_max"].value())
        max_font = max(self.sliders["font_min"].value(), self.sliders["font_max"].value())
        span_min = min(self.sliders["span_min"].value(), self.sliders["span_max"].value()) / 100
        span_max = max(self.sliders["span_min"].value(), self.sliders["span_max"].value()) / 100
        angle = float(self.sliders["angle"].value())
        output = Path(self.output.text())
        return SyntheticPageConfig(
            seed=self.sliders["seed"].value(),
            output_dir=output,
            manifest_path=output / "stage1_pages_manifest.jsonl",
            image_count=self.sliders["count"].value(),
            page_width=self.sliders["width"].value(),
            page_height=self.sliders["height"].value(),
            page_color_temperature=self.sliders["page_warmth"].value(),
            random_page_size_enabled=True,
            page_size_presets=[
                {"name": "pocket", "width": 900, "height": 1350},
                {"name": "a6", "width": 1240, "height": 1748},
                {"name": "a5", "width": 1748, "height": 2480},
                {"name": "a4", "width": 2480, "height": 3508},
                {"name": "a3", "width": 3508, "height": 4961},
            ],
            dpi=300,
            font_paths=[resource_path("synthetic/fonts/NotoSansEthiopic-Regular.ttf"), Path("C:/Windows/Fonts/nyala.ttf")],
            dominant_font_probability=self.sliders["font_dominance"].value() / 100,
            font_size_points=list(range(min_font, max_font + 1)),
            preferred_font_size_points=[12, 13],
            preferred_font_probability=0.58,
            line_count_range=(min_lines, max_lines),
            page_text_span_range=(span_min, span_max),
            line_width_fill_range=(0.55, 0.95),
            continuous_text_probability=self.sliders["continuity"].value() / 100,
            paragraphs_per_page_range=(1, self.sliders["paragraphs"].value()),
            column_mode=self.column_mode.currentText(),
            columns=[1, 2],
            page_rotation_degrees=(-angle, angle),
            line_rotation_jitter_degrees=(-0.7, 0.7),
            source_mix={
                "scriptural_probability": self.sliders["scriptural"].value() / 100,
                "random_meaningless_enabled": self.meaningless_enabled.isChecked(),
                "random_meaningless_word_probability": self.sliders["random_meaningless"].value() / 100,
                "random_meaningful_word_probability": self.sliders["random_meaningful"].value() / 100,
                "random_paragraph_probability": self.sliders["random_paragraph"].value() / 100,
                "ethiopic_supplement_page_probability": self.sliders["supplement_pages"].value() / 100,
                "ethiopic_supplement_insert_rate": 0.15,
                "non_text_ornament_probability": self.sliders["ornament_pages"].value() / 100,
                "char_coverage_enabled": True,
                "char_coverage_page_probability": self.sliders["coverage_pages"].value() / 100,
                "char_coverage_chars_per_page": self.sliders["coverage_chars"].value(),
                "languages": ["amharic", "tigrinya", "geez"],
                "language_mode": self.language_mode.currentText(),
            },
            degradation={
                "enabled": True,
                "fade_probability": 0.68,
                "noise_probability": 0.85,
                "stain_probability": 0.55,
                "line_edge_cut_probability": 0.28,
                "partial_line_fade_probability": 0.35,
                "scan_crop_probability": 0.18,
                "center_erosion_probability": self.sliders["page_erosion"].value() / 100,
                "center_erosion_max_patches": 9,
                "char_erosion_probability": self.sliders["char_erosion"].value() / 100,
                "grunge_texture_probability": self.sliders["grunge"].value() / 100,
                "grunge_texture_strength": self.sliders["grunge"].value() / 100,
            },
        )

    def _preview_config(self) -> SyntheticPageConfig:
        config = self._config()
        return SyntheticPageConfig(
            **{**config.__dict__, "image_count": 1, "page_width": 900, "page_height": 1350, "random_page_size_enabled": False}
        )

    def _schedule_preview(self) -> None:
        self.preview_timer.start(500)

    def _render_preview(self) -> None:
        if self.preview_worker and self.preview_worker.isRunning():
            return
        self.preview_worker = PreviewWorker(self._preview_config())
        self.preview_worker.done.connect(self._set_preview)
        self.preview_worker.failed.connect(lambda error: self.preview_label.setText(error))
        self.preview_worker.start()

    def _set_preview(self, png_bytes: bytes) -> None:
        pixmap = QPixmap()
        pixmap.loadFromData(png_bytes, "PNG")
        self.preview_pixmap = pixmap
        zoom = self.sliders["preview_zoom"].value() / 100
        scaled = pixmap.scaled(int(pixmap.width() * zoom), int(pixmap.height() * zoom), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.preview_label.setPixmap(scaled)
        self.preview_label.resize(scaled.size())

    def _start(self) -> None:
        self.worker = GenerateWorker(self._config())
        self.worker.progress.connect(self.status.setText)
        self.worker.done.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.start()

    def _done(self, output: str) -> None:
        self.status.setText(f"Done: {output}")
        QMessageBox.information(self, "Done", f"Generated images in:\n{output}")

    def _failed(self, error: str) -> None:
        self.status.setText("Failed")
        QMessageBox.critical(self, "Generation failed", error)


def main() -> None:
    app = QApplication(sys.argv)
    window = GeneratorWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
