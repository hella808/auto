import ctypes as c
from ctypes import wintypes as w
import json,os,tempfile
from pathlib import Path
FILE=Path(os.environ['LOCALAPPDATA'])/'AX_TEAM_AX'/'access.dpapi'
class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('data',c.c_void_p)]
def transform(data,decode=False):
    crypt=c.WinDLL('crypt32',use_last_error=True)
    lib=c.WinDLL('kernel32',use_last_error=True)
    free=lib.LocalFree
    free.argtypes=[c.c_void_p]
    free.restype=c.c_void_p
    fn=crypt.CryptUnprotectData if decode else crypt.CryptProtectData
    fn.argtypes=[c.POINTER(Blob),c.c_void_p,c.POINTER(Blob),c.c_void_p,c.c_void_p,w.DWORD,c.POINTER(Blob)]
    fn.restype=w.BOOL
    buf=c.create_string_buffer(data)
    source=Blob(len(data),c.cast(buf,c.c_void_p))
    out=Blob()
    try:
        if not fn(c.byref(source),None,None,None,None,1,c.byref(out)):
            raise OSError('Ошибка защиты данных Windows')
        return c.string_at(out.data,out.size)
    finally:
        c.memset(buf,0,len(buf))
        if out.data:
            c.memset(out.data,0,out.size)
            free(out.data)
def write_json(path,value):
    raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    encrypted=transform(raw)
    if transform(encrypted,True)!=raw:raise OSError('Не удалось проверить сохранение')
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        f.write(encrypted)
    try:temp.replace(path)
    finally:temp.unlink(missing_ok=True)
def settings():
    try:raw=FILE.read_bytes()
    except FileNotFoundError:return {'users':{},'token':'','last':''}
    obj=json.loads(transform(raw,True).decode('utf-8'))
    if not isinstance(obj,dict) or not isinstance(obj.get('users'),dict) or not obj.get('token'):raise ValueError()
    return obj
def resolve(name):return settings()['users'][name.lstrip('@').casefold()]
