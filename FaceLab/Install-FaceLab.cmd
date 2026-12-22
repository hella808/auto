@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
echo === FaceLab · установка зависимостей ===

where py >nul 2>&1
if not errorlevel 1 (
  py -3.11 -c "import sys; assert sys.version_info[:2]==(3,11) and sys.maxsize>2**32" 2>nul
  if not errorlevel 1 goto py311
)
where python >nul 2>&1
if errorlevel 1 goto need
python -c "import sys; assert sys.version_info[:2]==(3,11) and sys.maxsize>2**32" 2>nul
if errorlevel 1 goto need
set PY=python
goto pip

:py311
set PY=py -3.11
goto pip

:need
echo Нужен Python 3.11 x64: https://www.python.org/downloads/windows/
echo При установке отметьте "Add python.exe to PATH" и Tcl/Tk.
pause
exit /b 1

:pip
echo Python: 
%PY% -c "import sys; print(sys.version)"
echo.
echo Установка пакетов...
%PY% -m pip install -U pip
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo Ошибка pip. Проверьте интернет и Python 3.11 x64.
  pause
  exit /b 1
)
echo.
echo Проверка моделей...
if not exist "models\face_detection_yunet_2023mar.onnx" (
  echo Нет models\face_detection_yunet_2023mar.onnx
  pause
  exit /b 1
)
if not exist "models\age-gender-recognition-retail-0013.bin" (
  echo Нет models\age-gender-recognition-retail-0013.bin
  pause
  exit /b 1
)
%PY% -c "import sys; sys.path.insert(0,'.'); from PIL import Image; import core, age; print('Импорт OK')"
if errorlevel 1 (
  echo Ошибка импорта модулей.
  pause
  exit /b 1
)
echo.
echo Готово. Запустите Check-FaceLab.cmd, затем положите эту папку FaceLab
echo рядом с AX_TEAM_AX.exe (на одном уровне).
pause
exit /b 0
