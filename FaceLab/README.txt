FaceLab для AX_TEAM — возраст по фото, если в анкете возраст не указан
======================================================================

КАК РАБОТАЕТ
------------
В AX_TEAM (screening / live) уже есть ветка:

  • есть кнопка «Написать»
  • фильтры «Подходит»
  • возраст/дата рождения НЕ указаны
  • включена оценка по фото (use_deepface)

→ снимается аватар → face_bridge → FaceLab\worker.py → возраст 25–59 → chat или skip.

Вам нужно только положить эту папку FaceLab рядом с EXE и поставить Python 3.11 + пакеты.


УСТАНОВКА (один раз)
--------------------
1. Распакуйте архив так, чтобы получилось:

     C:\...\AX_TEAM_AX.exe
     C:\...\FaceLab\
              worker.py
              core.py
              age.py
              modern.py
              models\
              Install-FaceLab.cmd
              Check-FaceLab.cmd

   Имя папки обязательно FaceLab (как ждёт face_bridge).

2. Установите Python 3.11 x64:
   https://www.python.org/downloads/windows/
   Галочки: Add to PATH, tcl/tk, pip.

3. В папке FaceLab запустите:
     Install-FaceLab.cmd
   затем:
     Check-FaceLab.cmd
   Должно появиться: {"ready": true}

4. Запустите AX_TEAM_AX.exe как обычно.
   Включите анализ / оценку по фото (если есть галочка).
   На анкетах без возраста в логе будет:
     «FaceLab · возраст не указан, проверяю фото»


ПРОВЕРКА ВРУЧНУЮ
----------------
  cd FaceLab
  python -I -S -B -u worker.py


ЗАВИСИМОСТИ
-----------
  Pillow, opencv-python, numpy, openvino
  (список в requirements.txt)

  Опционально MiVOLO: положите models\mivolo_v2_age.onnx —
  worker подхватит автоматически.


ДИАПАЗОН
--------
  Модель ориентирована на взрослых. В AX отбор по фото: примерно 25–59 лет.
  Лицо меньше ~62 px или вне диапазона → оценка пропускается.


ИСТОЧНИК AX
-----------
  Bytecode из https://github.com/karimarybal-dot/Auto3
  (AX_TEAM_AX.zip — только .pyc). face_bridge уже вызывает FaceLab\worker.py.
