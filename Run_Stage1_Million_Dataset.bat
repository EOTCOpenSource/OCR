@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
)
".venv\Scripts\python.exe" -m pip install -e .
echo This starts the full 1,000,000 page generation from a clean output folder.
echo Output: datasets\raw\synthetic\stage1_million
pause
".venv\Scripts\python.exe" scripts\synthetic\generate_pages.py --config configs\synthetic\stage1_million.json --count 1000000 --clean-output --clean-manifest
pause
