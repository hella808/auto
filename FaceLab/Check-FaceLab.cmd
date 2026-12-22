@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
echo FaceLab worker check...
where py >nul 2>&1 && py -3.11 -c "import sys; assert sys.version_info[:2]==(3,11)" 2>nul && goto run
where python >nul 2>&1 && python -c "import sys; assert sys.version_info[:2]==(3,11)" 2>nul && goto run_py
echo Нужен Python 3.11 x64 (py -3.11 или python).
pause
exit /b 1
:run
py -3.11 -c "from pathlib import Path; import sys; sys.path.insert(0,'.'); from PIL import Image; import core, age; print('OK models + imports')"
if errorlevel 1 goto fail
echo.
echo Запуск worker (Ctrl+C для выхода). Ожидается {"ready": true}
py -3.11 -I -S -B -u worker.py
goto end
:run_py
python -c "from pathlib import Path; import sys; sys.path.insert(0,'.'); from PIL import Image; import core, age; print('OK models + imports')"
if errorlevel 1 goto fail
echo.
python -I -S -B -u worker.py
goto end
:fail
echo Установите: pip install Pillow opencv-python numpy openvino
echo Модели должны лежать в models\
pause
exit /b 1
:end
