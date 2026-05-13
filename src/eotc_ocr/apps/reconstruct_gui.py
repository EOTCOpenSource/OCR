"""Qt GUI for reconstructing images from synthetic JSON labels."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QApplication, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QWidget

from eotc_ocr.synthetic_data.reconstruct import reconstruct_file


class ReconstructWorker(QThread):
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, label_path: str, output_path: str) -> None:
        super().__init__()
        self.label_path = label_path
        self.output_path = output_path

    def run(self) -> None:
        try:
            output = reconstruct_file(self.label_path, self.output_path or None)
            self.done.emit(str(output))
        except Exception as exc:
            self.failed.emit(str(exc))


class ReconstructWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("EOTC OCR JSON Reconstructor")
        self.resize(760, 220)
        self.worker: ReconstructWorker | None = None
        self.input_json = QLineEdit()
        self.output_png = QLineEdit()
        self.status = QLabel("Ready")
        self._build()

    def _build(self) -> None:
        layout = QGridLayout(self)
        input_row = QHBoxLayout()
        choose_input = QPushButton("JSON")
        choose_input.clicked.connect(self._choose_input)
        input_row.addWidget(self.input_json)
        input_row.addWidget(choose_input)
        layout.addLayout(input_row, 0, 0)
        output_row = QHBoxLayout()
        choose_output = QPushButton("PNG")
        choose_output.clicked.connect(self._choose_output)
        output_row.addWidget(self.output_png)
        output_row.addWidget(choose_output)
        layout.addLayout(output_row, 1, 0)
        run = QPushButton("Reconstruct")
        run.clicked.connect(self._start)
        layout.addWidget(run, 2, 0)
        layout.addWidget(self.status, 3, 0)

    def _choose_input(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose label JSON", "", "JSON labels (*.json);;All files (*.*)")
        if path:
            self.input_json.setText(path)
            self.output_png.setText(str(Path(path).with_name(f"{Path(path).stem}_reconstructed.png")))

    def _choose_output(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Choose output PNG", "", "PNG images (*.png)")
        if path:
            self.output_png.setText(path)

    def _start(self) -> None:
        if not self.input_json.text():
            QMessageBox.warning(self, "Missing JSON", "Choose a JSON label first.")
            return
        self.status.setText("Reconstructing")
        self.worker = ReconstructWorker(self.input_json.text(), self.output_png.text())
        self.worker.done.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.start()

    def _done(self, output: str) -> None:
        self.status.setText(f"Done: {output}")
        QMessageBox.information(self, "Done", f"Saved:\n{output}")

    def _failed(self, error: str) -> None:
        self.status.setText("Failed")
        QMessageBox.critical(self, "Reconstruction failed", error)


def main() -> None:
    app = QApplication(sys.argv)
    window = ReconstructWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
