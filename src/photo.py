"""Оценка возраста без загрузки фото на сервер."""
import json,subprocess
from pathlib import Path
from core import HERE
CACHE=HERE/"face-model-0222"

def analyze(path):
    src=Path(path)
    if src.suffix.lower() not in (".jpeg",".jpg",".png",".webp") or not src.is_file() or src.stat().st_size>15*1024**2:
        raise ValueError("Выберите JPG, PNG или WebP до 15 МБ")
    return analyze_bytes(src.read_bytes())

def analyze_bytes(data):
    if not data or len(data)>15*1024**2:raise ValueError("Нет фото или файл слишком большой")
    node=HERE/"node/node.exe"
    try:
        result=subprocess.run([str(node) if node.is_file() else "node",str(HERE/"estimate.cjs"),str(CACHE)],
            input=data,capture_output=True,timeout=65,creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError,subprocess.TimeoutExpired):
        raise RuntimeError("Проверка фото не запустилась или превысила время ожидания.") from None
    if result.returncode:
        raise RuntimeError("Проверьте установку Edge или Chrome, файлы модели и формат изображения.")
    return json.loads(result.stdout)
