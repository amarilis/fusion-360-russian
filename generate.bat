@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Генерация файлов перевода из установленной версии Fusion 360...
python "%~dp0tools\generate_ru.py"
if errorlevel 1 (
  echo.
  echo Генерация не выполнена.
  pause
  exit /b 1
)
echo.
pause
