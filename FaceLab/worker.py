#!/usr/bin/env python3
"""
FaceLab worker for AX_TEAM face_bridge.

Протокол (по одной JSON-строке):
  при старте:  {"ready": true}
  на каждую строку stdin: base64 изображения → ответ
    {"faces": 1, "age": 34}
    {"faces": 0}
    {"faces": 2}
    {"error": "..."}

Запуск: python -I -S -B -u worker.py
(как вызывает face_bridge.start)
"""
from __future__ import annotations

import base64
import io
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def reply(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def load_image_bytes(data: bytes):
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(data)).convert("RGB")
    return ImageOps.exif_transpose(img)


def estimate_age(img) -> dict:
    from core import detect_yunet
    from age import estimate as ov_estimate

    faces, _ = detect_yunet(img, threshold=0.55)
    n = len(faces)
    if n != 1:
        return {"faces": n}

    face = faces[0]
    age = None

    # MiVOLO, если модель лежит в models/
    mivolo = ROOT / "models" / "mivolo_v2_age.onnx"
    if mivolo.is_file():
        try:
            from modern import predict
            ages, _ = predict(img, [face], index=-1)
            age = ages[0]
        except Exception:
            age = None

    if age is None:
        age = ov_estimate(img, face)

    if age is None:
        return {"faces": 1}  # лицо есть, возраст вне диапазона / слишком мелкое

    return {"faces": 1, "age": float(age)}


def main() -> None:
    # Прогрев: проверяем, что модели на месте
    try:
        yunet = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
        ov_bin = ROOT / "models" / "age-gender-recognition-retail-0013.bin"
        if not yunet.is_file() or not ov_bin.is_file():
            reply({"error": "Нет models/ (YuNet или OpenVINO). Скопируйте models из FaceLab."})
            return
        # лёгкий импорт
        import core  # noqa: F401
        import age  # noqa: F401
    except Exception as exc:
        reply({"error": f"Инициализация: {exc}"})
        return

    reply({"ready": True})

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            raw = base64.b64decode(line, validate=False)
            if len(raw) < 64 or len(raw) > 15 * 1024 * 1024:
                reply({"error": "Некорректный размер фото"})
                continue
            img = load_image_bytes(raw)
            result = estimate_age(img)
            reply(result)
        except Exception as exc:
            reply({"error": str(exc) or traceback.format_exc(limit=1)})


if __name__ == "__main__":
    main()
