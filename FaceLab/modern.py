"""MiVOLO v2 age-only ONNX inference using a face and an empty body crop."""
from pathlib import Path
from functools import lru_cache
import hashlib
import numpy as np
from PIL import Image,ImageOps

MODEL=Path(__file__).resolve().parent/'models'/'mivolo_v2_age.onnx'
DIGEST='2db5e05be33b3f120518a86f29a4a65eb0a01c2967219b8787a7dead9b796951'
CPU='MiVOLO v2 · CPU'

def tensor(crop):
    square=ImageOps.pad(crop.convert('RGB'),(384,384),method=Image.Resampling.BILINEAR,color='black')
    data=np.zeros((2,384,384,3),np.float32)
    data[0]=np.asarray(square)
    data/=255
    data-=np.array([.485,.456,.406],np.float32)
    data/=np.array([.229,.224,.225],np.float32)
    return np.ascontiguousarray(data.transpose(0,3,1,2).reshape(1,6,384,384))

@lru_cache(maxsize=1)
def session(index):
    import onnxruntime as ort
    data=MODEL.read_bytes()
    if hashlib.sha256(data).hexdigest()!=DIGEST:
        raise ValueError(f'Проверьте файл {MODEL}. Распакуйте исходный архив ещё раз.')
    opt=ort.SessionOptions()
    opt.enable_mem_pattern=False
    opt.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    opt.intra_op_num_threads=4
    providers=['CPUExecutionProvider']
    if index>=0 and 'DmlExecutionProvider' in ort.get_available_providers():
        providers.insert(0,('DmlExecutionProvider',{'device_id':str(index)}))
    return ort.InferenceSession(data,sess_options=opt,providers=providers)

def predict(image,faces,index=0):
    if not faces:return [],'Нет лиц'
    try:
        sess=session(index)
        device=f'MiVOLO v2 · DirectML {index}' if 'DmlExecutionProvider' in sess.get_providers() else CPU
        ages=[]
        for d in faces:
            if min(d.x2-d.x1,d.y2-d.y1)<62:
                ages.append(None)
                continue
            crop=image.crop((d.x1,d.y1,d.x2,d.y2))
            x=tensor(crop)
            results=[]
            for sample in (x,x[:,:,:,::-1].copy()):
                val=sess.run(None,{sess.get_inputs()[0].name:sample})[0].item()
                if not np.isfinite(val):raise ValueError('Некорректная оценка модели')
                results.append(val)
            age=sum(results)/2
            ages.append(round(age) if 0<=age<=110 else None)
        return ages,device
    except Exception as exc:
        if index<0:raise
        print('DirectML:',exc)
        return predict(image,faces,-1)
