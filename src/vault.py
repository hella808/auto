"""AX_TEAM_AX: user-bound protection on Windows. No plaintext fallback."""
import ctypes as c
from ctypes import wintypes as w
import json
import re
from pathlib import Path
from core import ROOT

FILE=ROOT/'access.dpapi'

class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('data',c.c_void_p)]

def transform(data,decode=False):
    if not hasattr(c,'WinDLL'):
        raise OSError('Для защиты данных требуется Windows')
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

def read_json(path):
    return json.loads(transform(path.read_bytes(),True).decode('utf-8'))

def write_json(path,value):
    raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    encrypted=transform(raw)
    if transform(encrypted,True)!=raw:
        raise OSError('Не удалось проверить сохранение')
    temp=path.with_suffix('.tmp')
    temp.write_bytes(encrypted)
    temp.replace(path)

def settings():
    try:
        obj=read_json(FILE)
        if not isinstance(obj,dict) or not isinstance(obj.get('users'),dict) or not obj.get('token'):
            raise ValueError()
        return obj
    except FileNotFoundError:
        return {'users':{},'token':'','last':''}
    except (ValueError,OSError):
        raise ValueError('Не удалось открыть ключи. Проверьте учётную запись Windows.') from None

def save_user(alias,key,token):
    from accounts import normalize
    alias=normalize(alias)
    cfg=settings()
    users=cfg['users']
    key=key.strip() or users.get(alias,'')
    token=re.sub(r'^Bearer\s+','',token.strip(),flags=re.I) or cfg['token']
    if not re.fullmatch(r'[!-~]+',key) or not re.fullmatch(r'[!-~]+',token):
        raise ValueError('Укажите личный X-API-ключ и токен Dolphin без пробелов.')
    if any(v==key and k!=alias for k,v in users.items()):
        raise ValueError('Ключ уже привязан к другому имени.')
    users[alias]=key
    updated=dict(users=users,token=token,last=alias)
    write_json(FILE,updated)
    if settings()!=updated:
        raise OSError("Проверка сохранённого доступа не пройдена.")
    return alias

def configure(app):
    if app.active or app.directory.busy:return
    import tkinter as tk
    from tkinter import ttk,messagebox
    from ui import PANEL,MINT,MUTED,FG
    win=tk.Toplevel(app.root,bg=PANEL)
    win.title('AX_TEAM_AX · Доступ')
    win.resizable(False,False)
    win.transient(app.root)
    win.grab_set()
    def label(s,color=MUTED):
        tk.Label(win,text=s,font=('Segoe UI',10),bg=PANEL,fg=color,justify='left').pack(anchor='w',padx=22,pady=(10,3))
    def field(title,secret=True):
        label(title,FG)
        entry=ttk.Entry(win,width=46,show='•' if secret else '',exportselection=False)
        entry.pack(padx=22,fill='x')
        return entry
    label('Личный доступ · '+str(Path.home().name),MINT)
    alias=field('Юзернейм Telegram',False)
    alias.insert(0,app.username.get())
    key=field('Личный X-API-ключ')
    token=field('API-токен Dolphin для этого пользователя Windows')
    label('Ключи защищены Windows. Чтобы оставить прежний\\nключ или токен, не заполняйте его поле.'.replace('\\n','\n'))
    def import_cache():
        from tkinter import filedialog
        from checked_cache import CheckedCache
        path=filedialog.askopenfilename(parent=win,title='Импорт прежних ID',filetypes=[('VK ID','*.jsonl')])
        if not path:return
        try:
            old=CheckedCache(Path(path))
            current=CheckedCache()
            for group in {id(v):v for v in old.index.values()}.values():
                current.remember(*group)
            app.refresh_cache()
            messagebox.showinfo('AX_TEAM_AX',f'В кэше профилей · {len(current)}',parent=win)
        except (RuntimeError,OSError):
            messagebox.showerror('AX_TEAM_AX','Не удалось импортировать кэш.',parent=win)
    ttk.Button(win,text='Импорт прежнего vk_checked.jsonl',command=import_cache).pack(pady=(10,0))
    def submit():
        try:
            name=save_user(alias.get(),key.get(),token.get())
        except (ValueError,OSError) as exc:
            messagebox.showerror('AX_TEAM_AX',str(exc),parent=win)
            return
        win.destroy()
        app.username_var.set('@'+name)
        app.check_username()
        directory=app.directory
        directory.verified=False
        directory.rows=[]
        directory.render()
        directory.restore()
        if not directory.verified:directory.start()
    ttk.Button(win,text='Сохранить доступ',style='Go.TButton',command=submit).pack(fill='x',padx=22,pady=20)
    alias.focus_set()
