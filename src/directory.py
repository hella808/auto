import json
import vault
import hashlib
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import ttk
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from urllib.parse import urlsplit, parse_qs, urlencode
from ui import BG, PANEL, FG, FIELD, MINT, MUTED, EDGE, RED
from core import ROOT, load_dolphin_token

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

ENDPOINT="https://dolphin-anty-api.com/browser_profiles/list-cursor"

def fetch(token,cursor):
    params={"limit":50}
    if cursor:
        params["cursor"]=cursor
    url=ENDPOINT+"?"+urlencode(params)
    req=Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    with build_opener(NoRedirect).open(req,timeout=20) as response:
        return json.load(response)

def load_all(token,progress,get=fetch):
    rows={}
    cursor=None
    seen=set()
    total=0
    page=1
    while True:
        payload=get(token,cursor)
        batch=payload["data"]
        meta=payload.get("meta") or payload.get("pagination") or payload
        if not isinstance(batch,list):
            raise ValueError()
        total=int(meta.get("total") or total)
        for item in batch:
            uid=str(item["id"])
            if not uid.isdecimal() or not isinstance(item["name"],str):
                raise ValueError()
            rows[uid]={"id":uid,"name":item["name"]}
        progress(page,len(rows))
        link=payload.get("next_page_url",meta.get("next_page_url"))
        cursor=payload.get("next_cursor") or meta.get("next_cursor")
        if link:
            cursor=parse_qs(urlsplit(link).query).get("cursor",[cursor])[0]
            if not cursor:
                raise RuntimeError("Dolphin не вернул курсор следующей страницы.")
        if not cursor:
            if len(rows)<total or (len(batch)>=50 and not total and not any(
                k in obj for obj in (meta,payload) for k in ("next_page_url","next_cursor"))):
                raise RuntimeError("Неполный список. Обновите ещё раз.")
            return list(rows.values())
        if cursor in seen:
            raise RuntimeError("Dolphin повторил страницу. Попробуйте обновить список.")
        seen.add(cursor)
        page+=1
        if get is fetch:
            time.sleep(.35)

def matches(row,query):
    q=query.strip().casefold()
    name=row["name"].casefold()
    if q.startswith("#"):
        return bool(re.search(re.escape(q)+(r"(?![^\W\d_])" if q[-1].isalpha() else ""),name))
    return q in name or q in row["id"]

def fingerprint(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()

def cache_file():
    return ROOT / "profiles.dpapi"

class Directory:
    def __init__(self,app,panel,label):
        self.app,self.panel=app,panel
        self.rows=[]
        self.events=queue.Queue()
        self.busy=False
        self.owner=None
        self.verified=False
        self.token=""

        header=tk.Frame(panel,bg=PANEL)
        header.pack(fill="x")
        label(header,"Dolphin Anty",FG,14,True).pack(side="left")

        self.update=ttk.Button(header,text="Обновить список",style="Go.TButton",command=self.start)
        self.update.pack(side="right")

        self.status=label(panel,"Настройте подключение через «Доступ»",MUTED,9)
        self.status.pack(anchor="w",pady=(10,0))

        tk.Frame(panel,bg=EDGE,height=1).pack(fill="x",pady=16)

        self.app.search.bind("<KeyRelease>",lambda e:self.render())
        self.app.search.bind("<<Paste>>",lambda e:panel.after_idle(self.render))

    def restore(self):
        """Читает токен из файла и при наличии кэша загружает профили."""
        self.token = load_dolphin_token()
        if not self.token:
            self.status.configure(
                text="Укажите токен Dolphin в разделе «Доступ»",
                fg=RED
            )
            self.verified = False
            return

        self.owner = fingerprint(self.token)
        # Пытаемся взять кэш
        try:
            cache = vault.read_json(cache_file())
            if cache.get("owner") == self.owner:
                self.rows = [{"id": str(p["id"]), "name": str(p["name"])} for p in cache.get("rows", [])]
                self.verified = True
                self.status.configure(
                    text=f"Личный доступ · профилей в кэше {len(self.rows)}",
                    fg=MINT
                )
                self.render()
                return
        except Exception:
            pass

        self.status.configure(text="Токен найден · нажмите «Обновить список»", fg=MUTED)

    def render(self):
        a=self.app
        q=a.search.get()
        a.profiles={str(x["id"])+" · "+x["name"]:x for x in self.rows if matches(x,q)}
        a.profile.configure(values=list(a.profiles))
        if a.profile.get() not in a.profiles:
            a.profile.set(next(iter(a.profiles)) if len(a.profiles)==1 else "")
        a.matches.configure(text=f"{len(a.profiles)} из {len(self.rows)}")
        a.refresh()

    def start(self):
        if self.busy or self.app.active:
            return
        self.token = load_dolphin_token()
        if not self.token or not self.token.isascii() or any(c.isspace() for c in self.token):
            self.status.configure(text="Укажите токен Dolphin в разделе «Доступ»", fg=RED)
            return

        self.busy=True
        self.verified=False
        self.update.configure(state="disabled",text="Загрузка…")
        self.status.configure(
            text=f"Сохранено {len(self.rows)}  ·  Обновление…" if self.rows else "Запрашиваю список…",
            fg=MUTED
        )
        self.render()
        threading.Thread(target=self.worker,args=(self.token,),daemon=True).start()
        self.panel.after(80,self.poll)

    def worker(self,token):
        try:
            rows=load_all(token,lambda p,n:self.events.put(("progress",f"Страница {p}  ·  Загружено {n}")))
            self.events.put(("done",rows))
        except HTTPError as e:
            msg={401:"Проверьте токен в разделе «Доступ».",
                 403:"Проверьте доступ к профилям.",
                 404:"Уточните доступ к list-cursor у поддержки Dolphin.",
                 410:"Dolphin отключил этот метод API.",
                 429:"Повторите позже."}
            self.events.put(("denied" if e.code in (401,403) else "error",
                             f"Dolphin HTTP {e.code}  ·  "+msg.get(e.code,"Ошибка запроса.")))
        except RuntimeError as e:
            self.events.put(("error",str(e)))
        except Exception:
            self.events.put(("error","Проверьте подключение и формат ответа Dolphin."))

    def poll(self):
        while not self.events.empty():
            state,value=self.events.get()
            if state=="progress":
                self.status.configure(text=("Обновление  ·  " if self.rows else "")+value)
                continue
            self.busy=False
            self.update.configure(state="normal",text="Обновить список")
            if state=="done":
                self.verified=True
                self.owner=fingerprint(self.token)
                self.rows=value
                self.render()
                try:
                    vault.write_json(cache_file(),dict(owner=self.owner,rows=value))
                    self.status.configure(
                        text=f"Личный доступ · профилей сохранено {len(value)}",
                        fg=MINT
                    )
                except Exception:
                    self.status.configure(text="Профили загружены. Не удалось сохранить кэш.",fg=RED)
            else:
                if state=="denied":
                    self.rows=[]
                    self.render()
                    try:
                        cache_file().unlink(missing_ok=True)
                    except OSError:
                        pass
                self.status.configure(text=value+("  ·  Данные из кэша" if self.rows else ""),fg=RED)
            return
        self.panel.after(80,self.poll)
