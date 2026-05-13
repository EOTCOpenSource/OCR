@echo off
setlocal
set "APP=%~dp0OCR-Reconstruct.exe"
if exist "%APP%" (
  start "" "%APP%"
) else if exist "%~dp0dist\OCR-Reconstruct.exe" (
  start "" "%~dp0dist\OCR-Reconstruct.exe"
) else (
  echo OCR-Reconstruct.exe was not found. Build it with scripts\build_windows_apps.bat
  pause
)
