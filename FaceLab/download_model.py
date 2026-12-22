"""Download the official OpenCV YuNet weights; validate before replacing."""
from pathlib import Path
import hashlib
import urllib.request

ROOT = Path(__file__).resolve().parent
NAME = 'face_detection_yunet_2023mar.onnx'
DEST = ROOT / 'models' / NAME
URL = ('https://media.githubusercontent.com/media/opencv/opencv_zoo/main/'
       'models/face_detection_yunet/' + NAME)
SHA256 = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'

def main():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists() and hashlib.sha256(DEST.read_bytes()).hexdigest() == SHA256:
        print('YuNet is already installed.')
        return
    print('Downloading YuNet from official OpenCV Zoo...')
    with urllib.request.urlopen(URL, timeout=60) as response:
        content = response.read(2_000_001)
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise RuntimeError('Model checksum mismatch. See README for manual download.')
    temp = DEST.with_suffix('.tmp')
    temp.write_bytes(content)
    temp.replace(DEST)
    print('Installed:', DEST)

if __name__ == '__main__':
    main()
