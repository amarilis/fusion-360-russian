@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Восстановление языка Fusion 360 из бэкапа...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\restore.ps1"
if errorlevel 1 (
  echo.
  echo Восстановление не выполнено.
  pause
  exit /b 1
)
echo.
pause
