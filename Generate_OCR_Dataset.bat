@echo off
setlocal
set "APP=%~dp0OCR-Generate.exe"
if exist "%APP%" (
  start "" "%APP%"
) else if exist "%~dp0dist\OCR-Generate.exe" (
  start "" "%~dp0dist\OCR-Generate.exe"
) else (
  echo OCR-Generate.exe was not found. Build it with scripts\build_windows_apps.bat
  pause
)
