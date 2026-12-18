@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Создание бэкапа текущего языка Fusion 360...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\backup.ps1"
if errorlevel 1 (
  echo.
  echo Бэкап не создан.
  pause
  exit /b 1
)
echo.
pause
