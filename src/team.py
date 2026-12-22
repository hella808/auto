"""Small bounded worker pool and one synchronized profile history per run."""
from concurrent.futures import ThreadPoolExecutor
from threading import RLock, Event, Semaphore
from collections import deque
from checked_cache import CheckedCache,identity
from core import Cancelled,ROOT
from pathlib import Path
import vault,time

PHOTO_SLOT=Semaphore(1)
SAVE_LOCK=RLock()

def read_recipients(path):
    ids=set()
    for i,line in enumerate(Path(path).read_text('utf-8-sig').splitlines(),1):
        value=line.split('#',1)[0].strip()
        if not value:continue
        if value.isdecimal():value='id'+value
        slug=identity(value)
        if not slug:raise ValueError(f'Некорректный адрес VK в строке {i}')
        ids.add(slug)
    if not ids:raise ValueError('Список получателей пуст')
    return frozenset(ids)

class Shared:
    def __init__(self,allowed,cache=None):
        self.allowed=frozenset(allowed)
        self.cache=CheckedCache() if cache is None else cache
        self.lock=RLock()
        self.reserved={}
    def claim(self,worker,values):
        keys={identity(v) for v in values}-{''}
        with self.lock:
            if not keys.intersection(self.allowed):return False
            if any(self.reserved.get(k,worker)!=worker for k in keys):return False
            if self.cache.seen(*keys):
                self.cache.remember(*keys)
                return False
            for key in keys:self.reserved[key]=worker
            return True
    def release(self,worker):
        with self.lock:
            for k in list(self.reserved):
                if self.reserved[k]==worker:del self.reserved[k]
    def remember(self,*values):
        with self.lock:self.cache.remember(*values)

class Jobs:
    def __init__(self):
        self.path=ROOT/'jobs.dpapi'
        self.rows={}
        self.history={}
        self.stops={}
        self.states={}
        self.window=None
        if self.path.is_file():
            try:
                self.rows=vault.read_json(self.path)
                for pid,row in self.rows.items():
                    if row.get('progress'):self.report_previous(pid,row['progress'])
            except (ValueError,OSError):pass
    def report_previous(self,pid,value):
        self.history[pid]=deque(["Предыдущий запуск · "+value],maxlen=150)
    def save(self):
        vault.write_json(self.path,self.rows)
    def report(self,pid,text):
        self.history.setdefault(pid,deque(maxlen=150)).append(text)
        self.states[pid]=text
        if pid in self.rows and text.startswith(("Реакции ·","Использовано попыток","Отправлено ")):
            self.rows[pid]["progress"]=text
            if text.startswith("Использовано") or not getattr(self,"_saved",None) or time.monotonic()-self._saved>10:
                try:
                    self.save()
                    self._saved=time.monotonic()
                except OSError:
                    self.history[pid].append("Не удалось записать прогресс")
    def launch(self,rows,limit,stop,shared,args,events):
        from live import run
        def task(row):
            pid=row['id']
            class Signal:
                def is_set(self):return stop.is_set() or self.local.is_set()
                def wait(self,delay=0):
                    import time
                    end=time.monotonic()+delay
                    while not self.is_set() and time.monotonic()<end:
                        self.local.wait(max(0,min(.15,end-time.monotonic())))
                    return self.is_set()
            signal=Signal()
            signal.local=self.stops[pid]
            def log(msg):
                events.put((pid,str(msg).replace(args[0],'[скрыто]')))
            if signal.is_set():
                log('Остановлено')
                return
            log('В работе')
            try:
                run(row['url'],pid,row['count'],row['delay'],limit,signal,log,lambda n:None,*args,shared=shared)
                log('Завершено')
            except Cancelled:log('Остановлено')
            except (RuntimeError,ValueError) as e:log('Ошибка · '+str(e)[:160])
            except Exception as e:log('Ошибка · '+type(e).__name__)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(task,rows))

def show(app):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from live import post_url
    from ui import BG,FIELD,FG,MINT,MUTED,clock_seconds
    jobs=app.jobs
    if jobs.window and jobs.window.winfo_exists():
        jobs.window.lift()
        return
    w=jobs.window=tk.Toplevel(app.root,bg=BG)
    w.title('AX_TEAM_AX · Профили и посты')
    w.geometry('920x550')
    tk.Label(w,text='Выберите профиль и пост в главном окне, затем добавьте их здесь. Одновременно работают до двух профилей.',fg=FG,bg=BG,wraplength=790,justify='left').pack(anchor='w',padx=16,pady=12)
    tree=ttk.Treeview(w,columns=('profile','post','count','state'),show='headings',height=7)
    for col,name,width in zip(tree['columns'],['Профиль','Пост VK','Лимит','Состояние'],[190,255,60,330]):
        tree.heading(col,text=name)
        tree.column(col,width=width,minwidth=40)
    tree.pack(fill='both',expand=True,padx=16)
    actions=tk.Frame(w,bg=BG)
    actions.pack(fill='x',padx=16,pady=10)
    detail=tk.Text(w,height=10,bg=FIELD,fg=FG,relief='flat',wrap='word',padx=8,pady=8,state='disabled')
    detail.pack(fill='both',expand=True,padx=16,pady=(0,12))
    def selected():return next(iter(tree.selection()),None)
    def add():
        if app.active:return
        try:
            p=app.selected()
            if not p:raise ValueError('Выберите профиль в основном окне')
            pid=str(p['id'])
            row=dict(id=pid,name=p['name'],url=post_url(app.url.get()),count=int(app.count.get()),delay=clock_seconds(app.clock.get()))
            jobs.rows[pid]=row
            jobs.save()
            jobs.states[pid]='Готово'
            refresh()
            tree.selection_set(pid)
        except (ValueError,OSError) as exc:messagebox.showerror('Профили',str(exc),parent=w)
    def remove():
        pid=selected()
        if not app.active and pid:
            jobs.rows.pop(pid,None)
            try:jobs.save()
            except OSError:messagebox.showerror('Ошибка','Не удалось сохранить список',parent=w)
            tree.delete(pid)
    def halt():
        if app.active and selected() in jobs.stops:jobs.stops[selected()].set()
    def start():
        if not app.active and jobs.rows:app.start_jobs()
    def button(title,fn):
        b=tk.Button(actions,text=title,bg=FIELD,fg=MINT,relief='flat',command=fn,padx=9,pady=5)
        b.pack(side='left',padx=(0,6))
        return b
    change=[button('Добавить / обновить',add),button('Убрать',remove),button('Запустить все',start)]
    one=button('Стоп выбранного',halt)
    all_btn=button('Стоп все',lambda:app.stop.set() if app.active and app.batch else None)
    last=[None]
    def refresh():
        for pid,row in jobs.rows.items():
            vals=(row['name'],row['url'],row['count'],jobs.states.get(pid,'Готово'))
            if tree.exists(pid):tree.item(pid,values=vals)
            else:tree.insert('', 'end',iid=pid,values=vals)
        for b in change:b.configure(state='disabled' if app.active else 'normal')
        for b in (one,all_btn):b.configure(state='normal' if app.active and app.batch else 'disabled')
        text='\n'.join(jobs.history.get(selected(),())) or 'Выберите строку для просмотра журнала'
        if text!=last[0]:
            detail.configure(state='normal')
            detail.delete('1.0','end')
            detail.insert('end',text)
            detail.see('end')
            detail.configure(state='disabled')
            last[0]=text
    def tick():
        if w.winfo_exists():
            refresh()
            w.after(450,tick)
    tick()
