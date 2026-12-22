"""Estimate apparent adult age locally. Separate outputs for apparent age and the two model classes."""
from functools import lru_cache
import math
from pathlib import Path
import numpy as np
from PIL import Image

NAME = 'age-gender-recognition-retail-0013'
BASE = Path(__file__).resolve().parent / 'models'
URL = f'https://storage.openvinotoolkit.org/repositories/open_model_zoo/2022.1/models_bin/2/{NAME}/FP32/'
HASHES = {
    'xml': '23ab6728f25992e6d119411e7e7242ff0260b34354ca7f581a116d16715261ba',
    'bin': '827dd202bea64dd755ed2b767ef8625e89d84b27dd14ed53a9d194592fa90d3a'
}

def install():
    import hashlib
    from urllib.request import urlopen
    BASE.mkdir(exist_ok=True)
    for ext, digest in HASHES.items():
        path = BASE / f'{NAME}.{ext}'
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        print('Downloading', path.name)
        with urlopen(URL+path.name, timeout=90) as response:
            data = response.read(12_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'Checksum failed: {path.name}')
        tmp = path.with_suffix('.part')
        tmp.write_bytes(data)
        tmp.replace(path)
    engine()
    print('Age model ready.')

@lru_cache(maxsize=2)
def engine(sex=False):
    import openvino as ov
    core = ov.Core()
    import hashlib
    buffers = {}
    for ext, digest in HASHES.items():
        path = BASE / f'{NAME}.{ext}'
        try:
            data = path.read_bytes()
        except FileNotFoundError as e:
            raise RuntimeError(f'Отсутствует {path.name}. Запустите setup.bat с подключением к интернету.') from e
        except OSError as e:
            raise RuntimeError(f'Нет доступа к {path}: {e}') from e
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f'Файл {path.name} повреждён или отличается от ожидаемой версии. Запустите setup.bat.')
        buffers[ext] = data
    # Pass both IR buffers directly to avoid Windows path conversion.
    model = core.read_model(model=buffers['xml'], weights=buffers['bin'])
    size = 2 if sex else 1
    age_out, = [port for port in model.outputs if math.prod(port.shape)==size]
    sub = ov.Model([age_out], model.get_parameters(), 'FaceLabAge')
    return core.compile_model(sub, 'CPU')

def face_tensor(image, face):
    if min(face.x2-face.x1,face.y2-face.y1) < 62:
        return None
    crop = image.crop((face.x1,face.y1,face.x2,face.y2)).resize((62,62),Image.Resampling.BILINEAR)
    tensor = np.ascontiguousarray(np.asarray(crop,dtype=np.float32)[:,:,::-1].transpose(2,0,1)[None])
    return tensor

def classify(image, face, predictor=None):
    tensor=face_tensor(image,face)
    if tensor is None:return None
    if predictor is None:predictor=engine(True)
    scores=np.asarray(predictor([tensor])[0]).ravel()
    if scores.size!=2 or not np.isfinite(scores).all() or scores.max()<0.8:
        return None
    return ('F','M')[int(scores.argmax())]

def estimate(image, face, predictor=None):
    tensor=face_tensor(image,face)
    if tensor is None:return None
    if predictor is None:
        predictor = engine()
    value = float(predictor([tensor])[0].item()) * 100
    return round(value) if 18 <= value <= 75 else None

if __name__ == '__main__':
    install()
