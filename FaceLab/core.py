"""Local detector and annotation helpers; no identification or face database."""
from dataclasses import dataclass
from pathlib import Path
import math
from PIL import Image, ImageOps, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = ROOT / 'models' / 'face_detection_yunet_2023mar.onnx'
IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}

@dataclass(frozen=True)
class Detection:
    x1: float
    y1: float
    x2: float
    y2: float
    score: float

def load_image(path):
    with Image.open(path) as raw:
        return ImageOps.exif_transpose(raw).convert('RGB')

def clipped(x1, y1, x2, y2, score, w, h):
    if not all(math.isfinite(v) for v in (x1,y1,x2,y2,score)):
        return None
    x1, x2 = max(0, min(w,x1)), max(0,min(w,x2))
    y1, y2 = max(0, min(h,y1)), max(0,min(h,y2))
    return Detection(x1,y1,x2,y2,score) if x2>x1 and y2>y1 else None

def detect_yunet(image, threshold):
    import cv2
    import numpy as np
    import hashlib
    from download_model import SHA256
    try:
        model_bytes = DEFAULT_MODEL.read_bytes()
    except OSError as exc:
        raise RuntimeError(f'Не удалось открыть YuNet. Проверьте доступ к файлу и запустите setup.bat.\n{exc}') from exc
    if hashlib.sha256(model_bytes).hexdigest() != SHA256:
        raise ValueError('Файл YuNet повреждён или имеет другую версию. Запустите setup.bat для восстановления.')
    # Bound memory on huge photographs and map results to original pixels.
    w,h = image.size
    ratio = min(1., 1600/max(w,h))
    nw,nh = max(1,round(w*ratio)),max(1,round(h*ratio))
    scaled = image.resize((nw,nh), Image.Resampling.BILINEAR)
    # Pad the image to at least 32 pixels; crop predictions back.
    rgb = np.asarray(scaled)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    pw,ph = max(nw,32),max(nh,32)
    bgr = cv2.copyMakeBorder(bgr,0,ph-nh,0,pw-nw,cv2.BORDER_CONSTANT,value=(0,0,0))
    detector = cv2.FaceDetectorYN.create('onnx', np.frombuffer(model_bytes, np.uint8), np.empty(0, np.uint8), (pw,ph), threshold, 0.3, 5000)
    _, faces = detector.detect(bgr)
    out = []
    for row in ([] if faces is None else faces):
        x,y,bw,bh = map(float,row[:4])
        d = clipped(x*w/nw,y*h/nh,(x+bw)*w/nw,(y+bh)*h/nh,float(row[-1]),w,h)
        if d: out.append(d)
    return sorted(out,key=lambda r:r.score,reverse=True), 'CPU / YuNet'

def detect_custom(image, threshold, weights, prefer_gpu=True):
    import torch
    from ultralytics import YOLO
    if not Path(weights).is_file():
        raise FileNotFoundError('Файл весов не найден.')
    model = YOLO(str(weights), task='detect')
    names = model.names
    if len(names) != 1 or names[0] != 'face':
        raise ValueError('Ожидается модель с одним классом face, обученная этим проектом.')
    device = 0 if prefer_gpu and torch.cuda.is_available() else 'cpu'
    results = model.predict(image, conf=threshold, imgsz=640, device=device, verbose=False)
    out = []
    w,h = image.size
    for result in results:
        for box, score in zip(result.boxes.xyxy.cpu().tolist(),result.boxes.conf.cpu().tolist()):
            d = clipped(*box,float(score),w,h)
            if d: out.append(d)
    return sorted(out,key=lambda r:r.score,reverse=True), ('CUDA / YOLO' if device == 0 else 'CPU / YOLO')

def draw_boxes(image, detections, ages=None, sexes=None):
    out = image.copy()
    draw = ImageDraw.Draw(out)
    width = max(2,round(min(image.size)/250))
    font = ImageFont.load_default(size=max(12,round(min(image.size)/45)))
    for i,d in enumerate(detections,1):
        draw.rectangle((min(d.x1,image.width-1),min(d.y1,image.height-1),min(d.x2,image.width-1),min(d.y2,image.height-1)),outline='#36e7ac',width=width)
        label = f'Face {i}  {d.score:.0%}'
        if ages is not None:
            years = ages[i-1]
            label = f'#{i}  ~{years} yr' if years is not None else f'#{i}  --'
        if sexes is not None:
            if ages is None:label=f'#{i}'
            label+='  '+(sexes[i-1] or '?')
        _,_,tw,th = draw.textbbox((0,0),label,font=font)
        x = max(0,min(d.x1,image.width-tw-8))
        y = max(0,d.y1-th-9)
        draw.rectangle((x,y,x+tw+8,y+th+8),fill='#36e7ac')
        draw.text((x+4,y+2),label,fill='#10241d',font=font)
    return out

def encode_box(box,w,h):
    x1,y1,x2,y2=box
    return ((x1+x2)/(2*w),(y1+y2)/(2*h),(x2-x1)/w,(y2-y1)/h)

def decode_label(line,w,h):
    fields = line.split()
    if len(fields)!=5 or fields[0]!='0':
        raise ValueError('Ожидается строка: 0 cx cy width height')
    cx,cy,bw,bh=map(float,fields[1:])
    if not all(math.isfinite(v) for v in (cx,cy,bw,bh)) or not (0<bw<=1 and 0<bh<=1):
        raise ValueError('Координаты/размеры некорректны')
    coords=(cx-bw/2,cy-bh/2,cx+bw/2,cy+bh/2)
    if min(coords)<-1e-6 or max(coords)>1+1e-6:
        raise ValueError('Рамка выходит за границы фото')
    return tuple(max(0,min(1,v))*dim for v,dim in zip(coords,(w,h,w,h)))

def read_labels(path,w,h):
    return [decode_label(line,w,h) for line in Path(path).read_text(encoding='utf-8-sig').splitlines() if line.strip()]

def write_labels(path,boxes,w,h):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    lines=['0 '+' '.join(f'{v:.8f}' for v in encode_box(b,w,h)) for b in boxes]
    path.write_text('\n'.join(lines)+ ('\n' if lines else ''),encoding='utf-8')
