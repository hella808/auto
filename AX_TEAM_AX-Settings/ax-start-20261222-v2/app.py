"""One-time local provisioning for AX_TEAM_AX Team (Windows x64, 20261221d)."""
from pathlib import Path
import os
import re
import sys
import json

NAMES = ('blesssedxgod','OTHALADAGAZ','PCWYS735','l_vvm')
ALLOWED = {item.casefold():item for item in NAMES}
HERE=Path(__file__).resolve().parent

def username(value):
    name=value.strip().removeprefix('@').casefold()
    if name not in ALLOWED:
        raise ValueError('Укажите одно из четырёх имён в списке.')
    return name

def parse_pairs(text):
    pairs={}
    for i,raw in enumerate(text.splitlines(),1):
        if not raw.strip():continue
        row=re.fullmatch(r'\s*(@?[a-zA-Z0-9_]+)\s*[-–—:=]\s*(gs_live_[A-Za-z0-9_-]+)\s*',raw)
        if not row:
            raise ValueError(f'Строка {i} не соответствует формату @имя - ключ.')
        name=username(row[1])
        if name in pairs or row[2] in pairs.values():
            raise ValueError(f'Строка {i} повторяет имя или ключ.')
        pairs[name]=row[2]
    if not pairs:raise ValueError('Скопируйте хотя бы одну строку с именем и ключом.')
    return pairs

def prepare(current,updates,selected,dolphin):
    selected=username(selected)
    users=dict(current['users'])
    for name,value in updates.items():
        name=username(name)
        if not re.fullmatch(r'gs_live_[A-Za-z0-9_-]+',value):
            raise ValueError('Проверьте формат ключа для @'+ALLOWED[name])
        users[name]=value
    if not users.get(selected):
        raise ValueError('Для выбранного имени ещё нет ключа.')
    if len(set(users.values()))!=len(users):
        raise ValueError('Один ключ связан с разными именами. Изменения не сохранены.')
    token=re.sub(r'^Bearer\s+','',dolphin.strip(),flags=re.I) or current['token']
    if not re.fullmatch(r'[!-~]+',token):
        raise ValueError('При первой настройке нужен общий токен Dolphin.')
    return dict(current,users=users,token=token,last=selected)

def commit(vault,accounts,updated):
    destination=vault.FILE
    previous=destination.read_bytes() if destination.exists() else None
    vault.write_json(destination,updated)
    try:
        if vault.settings()!=updated or any(accounts.resolve('@'+name)!=key for name,key in updated['users'].items() if name in ALLOWED):
            raise ValueError('Ошибка проверки')
    except Exception:
        if previous is None:
            destination.unlink(missing_ok=True)
        else:
            tmp=destination.with_suffix('.restore')
            tmp.write_bytes(previous)
            tmp.replace(destination)
        raise ValueError('Запись отменена. Не удалось проверить привязки.') from None

def launch(target,lock):
    if target.name.casefold()!='ax_team_ax.exe' or not target.is_file() or target.is_symlink():
        raise ValueError('Выберите оригинальный файл AX_TEAM_AX.exe.')
    if lock:lock.close()
    os.startfile(str(target), 'open', cwd=str(target.parent))

def main():
    import tkinter as tk
    from tkinter import messagebox
    import msvcrt
    root=tk.Tk()
    root.withdraw()
    lock=None
    try:
        data=Path(sys.executable).resolve().parents[2]/'AX_TEAM_AX-App-Data'
        if data.is_dir():
            lock=(data/'running.lock').open('a+b')
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        messagebox.showerror('AX_TEAM_AX','Закройте AX_TEAM_AX и повторите настройку.')
        return
    try:
        import storage as vault
        accounts=vault
        current=vault.settings()
    except Exception:
        messagebox.showerror('AX_TEAM_AX','Хранилище недоступно. Проверьте пользователя Windows и версию Team. Данные не изменены.')
        return
    root.title('AX_TEAM_AX  /  Настройка доступа')
    root.resizable(False,False)
    bg,fg,muted,accent,field='#10141a','#f7f9fc','#bac7d6','#6fe6c5','#222c38'
    root.configure(bg=bg,padx=24,pady=20)
    def label(text,color=fg,size=10,bold=False):
        w=tk.Label(root,text=text,fg=color,bg=bg,anchor='w',justify='left',wraplength=505,
             font=('Segoe UI',size,'bold' if bold else 'normal'))
        w.pack(fill='x',pady=(4,4))
        return w
    def entry(hidden=False):
        w=tk.Entry(root,width=49,show='•' if hidden else '',exportselection=False,relief='flat',
                   bg=field,fg=fg,insertbackground=accent,font=('Segoe UI',12))
        w.pack(fill='x',ipady=6,pady=(0,7))
        return w
    def button(title,command,primary=False):
        w=tk.Button(root,text=title,command=command,bg=accent if primary else field,
            fg=bg if primary else accent,activebackground=muted,activeforeground=bg,
            relief='flat',bd=0,pady=7,cursor='hand2',font=('Segoe UI',10,'bold'))
        w.pack(fill='x',pady=(6,6))
    label('AX_TEAM_AX',accent,16,True)
    label('Юзернейм Telegram для запуска',fg,11,True)
    name=entry()
    if current.get('last','') in ALLOWED:name.insert(0,'@'+ALLOWED[current['last']])
    pending={}
    status=label('',muted)
    def refresh(*_):
        out=[]
        for k,v in ALLOWED.items():
            state='готов к записи' if k in pending else 'сохранён' if k in current['users'] else 'нет ключа'
            out.append('@'+v+'   ·   '+state)
        status.configure(text='\n'.join(out))
    refresh()
    def paste():
        try:
            rows=parse_pairs(root.clipboard_get())
            pending.clear()
            pending.update(rows)
            if len(rows)==1:
                name.delete(0,'end')
                name.insert(0,'@'+ALLOWED[next(iter(rows))])
            refresh()
        except tk.TclError:messagebox.showerror('Импорт','В буфере обмена нет текста.')
        except ValueError as exc:messagebox.showerror('Импорт',str(exc))
    button('Вставить привязки из буфера обмена',paste)
    label('Одна строка на человека в формате @username - ключ. Импортируйте только те ключи, которые можно использовать в этой учётной записи Windows.',muted)
    label('Токен Dolphin'+('  ·  оставьте пустым, чтобы сохранить текущий' if current['token'] else '  ·  нужен при первой настройке'))
    token=entry(True)
    def save(start=True):
        try:
            updated=prepare(current,pending,name.get(),token.get())
            replaced=[ALLOWED[k] for k,v in pending.items() if k in current['users'] and v!=current['users'][k]]
            if token.get().strip() and current['token']!=updated['token'] and current['token']:
                replaced.append('Dolphin')
            if replaced and not messagebox.askyesno('Замена','Заменить сохранённые значения для '+', '.join(replaced)+'?',default='no'):
                return
            if vault.settings()!=current:
                raise ValueError('Настройки изменились. Откройте программу заново.')
            commit(vault,accounts,updated)
        except ValueError as e:
            messagebox.showerror('Настройка',str(e))
            return
        except Exception:
            messagebox.showerror('Настройка','Не удалось сохранить доступ. Проверьте права пользователя Windows.')
            return
        token.delete(0,'end')
        if not start:
            messagebox.showinfo('AX_TEAM_AX','Настройки сохранены.')
            root.destroy()
            return
        from tkinter import filedialog
        target=data.parent/'AX_TEAM_AX.exe'
        while True:
            if not target.is_file():
                chosen=filedialog.askopenfilename(parent=root,initialdir=str(data.parent),
                    title='Настройки сохранены. Выберите AX_TEAM_AX.exe',
                    filetypes=[('AX_TEAM_AX.exe','AX_TEAM_AX.exe'),('Программы','*.exe')])
                if not chosen:break
                target=Path(chosen)
            try:
                launch(target,lock)
                break
            except ValueError as exc:
                messagebox.showerror('AX_TEAM_AX',str(exc))
                target=data.parent/'AX_TEAM_AX.exe'
            except OSError as exc:
                messagebox.showerror('AX_TEAM_AX',f'Настройки сохранены. Windows не удалось открыть {target}. {exc}')
                break
        root.destroy()
    label('Будет открыт файл AX_TEAM_AX.exe из папки запуска. Если его там нет, выберите его в окне Windows.',muted)
    button('Сохранить и запустить AX_TEAM_AX',save,True)
    button('Только сохранить',lambda:save(False))
    root.deiconify()
    name.focus_set()
    root.mainloop()
    if lock:lock.close()

if __name__=='__main__':main()
