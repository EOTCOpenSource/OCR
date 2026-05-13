@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
)
".venv\Scripts\python.exe" -m pip install -e ".[dev]" pyinstaller
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name OCR-Generate --add-data "synthetic;synthetic" --paths src src\eotc_ocr\apps\generator_gui.py
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name OCR-Reconstruct --add-data "synthetic;synthetic" --paths src src\eotc_ocr\apps\reconstruct_gui.py
copy /Y "dist\OCR-Generate.exe" "OCR-Generate.exe" >nul
copy /Y "dist\OCR-Reconstruct.exe" "OCR-Reconstruct.exe" >nul
echo Built OCR-Generate.exe and OCR-Reconstruct.exe
pause
