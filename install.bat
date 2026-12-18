@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Установка русификатора Fusion 360...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1"
if errorlevel 1 (
  echo.
  echo Установка не выполнена.
  pause
  exit /b 1
)
echo.
pause
