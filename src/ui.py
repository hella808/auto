"""Оформление главного окна и журнала."""
import tkinter as tk
from tkinter import ttk
from time import strftime

BG, PANEL, FIELD = "#08090b", "#121417", "#1b1e22"
EDGE, FG, MUTED = "#30343a", "#f4f6f7", "#a3acb7"
MINT, RED, AMBER = "#60edbd", "#ff808b", "#f8c679"


def build(a, root):
    root.title("AX_TEAM_AX")
    root.configure(bg=BG)
    root.minsize(935, 590)
    root.geometry("1120x735")
    root.option_add("*Font", "{Segoe UI} 10")
    for k,v in dict(background=FIELD, foreground=FG, selectBackground="#29594e",
                    selectForeground=FG, relief="flat", borderWidth=0).items():
        root.option_add("*TCombobox*Listbox."+k,v)
    style = ttk.Style(root)
    style.theme_use("clam")
    for name in ("TCombobox","TEntry"):
        style.configure(name, fieldbackground=FIELD, background=FIELD, foreground=FG,
                        bordercolor=EDGE, lightcolor=FIELD, darkcolor=FIELD,
                        arrowcolor=MUTED, arrowsize=14, padding=8, insertcolor=FG,
                        selectbackground="#29594e", selectforeground=FG)
        style.map(name, fieldbackground=[("readonly",FIELD),("disabled",PANEL)],
                  background=[("active",EDGE),("readonly",FIELD)],
                  bordercolor=[("focus",MINT),("active","#525961")],
                  foreground=[("disabled",MUTED)])
    for name,base,hover in (("Go",MINT,"#84f6d1"),("Stop",RED,"#ff9da5")):
        key = name+".TButton"
        style.configure(key,font=("Segoe UI",11,"bold"), foreground=BG,
                        padding=10,relief="flat",borderwidth=0,background=base)
        style.map(key,background=[("disabled",EDGE),("pressed",base),("active",hover)],
                  foreground=[("disabled",MUTED)])
    style.configure("Vertical.TScrollbar",background=EDGE,troughcolor=PANEL,
                    bordercolor=PANEL,lightcolor=EDGE,darkcolor=EDGE,arrowcolor=MUTED,
                    arrowsize=11)
    style.map("Vertical.TScrollbar",background=[("active","#484e56")])
    style.configure("Horizontal.TProgressbar",background=MINT,troughcolor=EDGE,
                    borderwidth=0,bordercolor=EDGE,lightcolor=MINT,darkcolor=MINT)

    def label(parent,text,color=FG,size=10,bold=False):
        return tk.Label(parent,text=text,bg=parent["bg"],fg=color,bd=0,padx=0,pady=0,
                        font=("Segoe UI",size,"bold" if bold else "normal"))

    main = tk.Frame(root, bg=BG)
    main.pack(fill="both", expand=True)
    top = tk.Frame(main,bg=BG)
    top.pack(fill="x",padx=24,pady=(19,17))
    mark = tk.Canvas(top,width=36,height=36,bg=BG,highlightthickness=0)
    mark.pack(side="left",padx=(0,10))
    for x,h in ((5,10),(13,24),(21,16),(29,8)):
        mark.create_line(x,18-h/2,x,18+h/2,width=5,capstyle="round",fill=MINT)
    label(top,"AX_TEAM_AX",FG,17,True).pack(side="left")
    a.status = label(top,"●   Готово к запуску",MINT)
    a.status.pack(side="right")
    import vault
    a.access_button=tk.Button(top,text="Доступ",command=lambda:vault.configure(a),
        bg=FIELD,fg=MINT,activebackground=EDGE,activeforeground=MINT,relief="flat",
        cursor="hand2",padx=14,pady=5)
    a.access_button.pack(side="left",padx=18)
    import team
    for title,fn in [("Профили и посты",lambda:team.show(a)),("Получатели · TXT",a.recipients)]:
        b=tk.Button(top,text=title,command=fn,bg=FIELD,fg=MINT,activebackground=EDGE,
            activeforeground=MINT,relief="flat",cursor="hand2",padx=10,pady=5)
        b.pack(side="left",padx=(0,8))
    a.choose_button=b
    body = tk.Frame(main,bg=BG)
    from directory import Directory
    body.pack(fill="both",expand=True,padx=24,pady=(0,22))
    body.rowconfigure(0,weight=1)
    for col in (0,1):
        body.columnconfigure(col,weight=1,uniform="panel")
    def panel(col):
        f = tk.Frame(body,bg=PANEL,padx=20,pady=17,highlightthickness=1,
                     highlightbackground="#23262b")
        f.grid(row=0,column=col,sticky="nsew",padx=(0,8) if not col else (8,0))
        return f
    left,right = panel(0),panel(1)
    left.columnconfigure(0,weight=1,uniform="form")
    left.columnconfigure(1,weight=1,uniform="form")
    label(left,"Проверка VK",FG,14,True).grid(row=0,column=0,sticky="w")
    def field(row,col,title,values=None,editable=False,span=1):
        pos = dict(column=col,columnspan=span,sticky="ew",
                   padx=0 if span==2 else ((7,0) if col else (0,7)))
        caption = label(left,title,MUTED)
        caption.configure(anchor="w")
        caption.grid(row=row,pady=(11,5),**pos)
        if values is None:
            w = ttk.Entry(left,width=1)
        else:
            w = ttk.Combobox(left,values=values,width=1,height=10,
                             state="normal" if editable else "readonly")
            if values:
                w.current(0)
        w.grid(row=row+1,**pos)
        return w
    a.search=field(1,0,"Поиск по #тегу, названию или ID",span=2)
    a.matches=label(left,"0 из 0",MINT,9)
    a.matches.grid(row=1,column=1,sticky="e",pady=(11,5))
    a.profile=field(3,0,"Профиль",[],False,2)
    a.url=field(5,0,"Запись VK · https://vk.com/wall-123_456",span=2)

    # --- Количество сообщений (1–20) и интервал ---
    label(left,"Попыток · 1–20",MUTED).grid(row=7,column=0,sticky="w",pady=(11,5))
    label(left,"Между анкетами · ММ:СС",MUTED).grid(row=7,column=1,sticky="w",pady=(11,5))
    a.count = ttk.Combobox(left, values=[str(i) for i in range(1,21)], state="readonly", width=1)
    a.count.set("5")
    a.count.grid(row=8, column=0, sticky="ew", padx=(0,7))
    a.clock = ttk.Entry(left, width=1)
    a.clock.insert(0, "00:30")
    a.clock.grid(row=8, column=1, sticky="ew", padx=(7,0))
    a.deepface_var = tk.StringVar(value="on")
    a.photo_toggle = tk.Checkbutton(left, text="Оценивать возраст по фото, если он не указан",
        onvalue="on", offvalue="off", variable=a.deepface_var, bg=PANEL, fg=FG,
        activebackground=PANEL, activeforeground=MINT, selectcolor=FIELD,
        highlightthickness=0, bd=0, font=("Segoe UI", 10))
    a.photo_toggle.grid(row=10,columnspan=2,sticky="w",pady=(12,0))

    a.wedding=tk.BooleanVar(value=True)
    a.wedding_button=tk.Checkbutton(left,text="Пропускать возможные свадебные фото",variable=a.wedding,
        bg=PANEL,fg=FG,activebackground=PANEL,activeforeground=MINT,selectcolor=FIELD,
        highlightthickness=0,bd=0,font=("Segoe UI",10))
    a.wedding_button.grid(row=11,columnspan=2,sticky="w",pady=(4,0))
    label(left,"Сообщение VK",MUTED).grid(row=12,columnspan=2,sticky="w",pady=(12,4))
    msg_frame = tk.Frame(left, bg=FIELD, highlightbackground=EDGE, highlightthickness=1)
    msg_frame.grid(row=13, columnspan=2, sticky="nsew", pady=(0,4))
    left.rowconfigure(13, weight=1)
    a.message = tk.Text(msg_frame, height=5, width=1, wrap="word", bg=FIELD, fg=FG,
                        insertbackground=FG, relief="flat", bd=0, padx=10, pady=8,
                        font=("Segoe UI", 10))
    a.message.pack(fill="both", expand=True)
    label(left,"Заполненный текст отправляется автоматически.",AMBER,9).grid(
        row=14,columnspan=2,sticky="w",pady=(4,0))
    a.button = ttk.Button(left,text="▶   Старт",style="Go.TButton",command=a.toggle,cursor="hand2")
    a.button.grid(row=16,columnspan=2,sticky="ew",pady=(16,0))

    label(right,"Telegram",FG,14,True).pack(anchor="w")
    label(right,"Юзернейм для выбора личного ключа",MUTED).pack(anchor="w",pady=(7,4))
    a.username_var = tk.StringVar(master=root)
    a.username = ttk.Entry(right,textvariable=a.username_var,exportselection=False)
    a.username.pack(fill="x")
    a.account_status=label(right,"Введите @username и нажмите Enter",MUTED,9)
    a.account_status.pack(anchor="w",pady=(5,0))
    def reset_status(*_):
        a.account_status.configure(text="Enter · проверить привязку",fg=MUTED)
    a.username_var.trace_add("write",reset_status)
    a.username.bind("<Return>",lambda e:(a.check_username(),"break")[1])
    a.username.bind("<FocusOut>",lambda e:a.check_username() if a.username.get().strip() else None)
    a.username.focus_set()
    tk.Frame(right,bg=EDGE,height=1).pack(fill="x",pady=14)
    a.directory=Directory(a,right,label)
    a.info = label(right,"",MUTED)
    a.info.pack(anchor="w",pady=(0,8))
    tk.Frame(right,bg=EDGE,height=1).pack(fill="x",pady=(0,16))
    cache_bar = tk.Frame(right,bg=PANEL)
    cache_bar.pack(fill="x",pady=(0,12))
    a.checked_label = label(cache_bar,"Проверено ранее · 0",MUTED)
    a.checked_label.pack(side="left")
    a.clear_checked = tk.Button(cache_bar,text="Очистить кэш",command=a.clear_cache,
        bg=FIELD,fg=FG,activebackground=EDGE,activeforeground=MINT,
        relief="flat",cursor="hand2",padx=10,pady=5)
    a.clear_checked.pack(side="right")
    bar = tk.Frame(right,bg=PANEL)
    bar.pack(fill="x",pady=(0,12))
    label(bar,"Журнал событий",FG,13,True).pack(side="left")
    log = tk.Frame(right,bg=BG)
    log.pack(fill="both",expand=True)
    scroll = ttk.Scrollbar(log)
    scroll.pack(side="right",fill="y")
    a.output = tk.Text(log,width=1,height=1,bg=BG,fg=FG,bd=0,highlightthickness=0,
                       padx=12,pady=10,wrap="word",spacing1=4,spacing3=5,state="disabled",
                       yscrollcommand=scroll.set,selectbackground="#29594e")
    a.output.pack(fill="both",expand=True)
    scroll.configure(command=a.output.yview)
    for tag,color in (("time","#8b95a2"),("ok",MINT),("warn",AMBER),("error",RED)):
        a.output.tag_configure(tag,foreground=color)
    a.output.tag_configure("time",font=("Consolas",10))
    append(a,"Загрузите TXT с ID согласившихся получателей. Для нескольких профилей откройте «Профили и посты».")
    a.hint = label(right,"До следующей анкеты   00:00",MUTED,10)
    a.hint.pack(anchor="w",pady=(12,0))
    root.update_idletasks()
    root.minsize(935,max(590,left.winfo_reqheight()+150))
    # Тёмная системная рамка на поддерживаемых версиях Windows.
    if root.tk.call("tk","windowingsystem") == "win32":
        import ctypes as c
        flag = c.c_int(1)
        hwnd = c.windll.user32.GetParent(root.winfo_id())
        c.windll.dwmapi.DwmSetWindowAttribute(hwnd,20,c.byref(flag),4)


def append(a,line):
    tag = "normal"
    if line.startswith(("Ошибка","Лимит исчерпан")):
        tag = "error"
    elif line.startswith(("Пропуск","Остановлено","Ожидание")):
        tag = "warn"
    elif line.startswith(("Завершено","Демо · имитация","Подходит","Приложение","Нажата")):
        tag = "ok"
    a.output.configure(state="normal")
    a.output.insert("end",strftime("%H:%M:%S  "),"time")
    a.output.insert("end",line+"\n",tag)
    if int(a.output.index("end-1c").split(".")[0])>500:a.output.delete("1.0","101.0")
    a.output.see("end")
    a.output.configure(state="disabled")

def clock_seconds(text):
    import re
    match=re.fullmatch(r"([0-9]{2}):([0-5][0-9])",text.strip())
    if not match:
        raise ValueError("Введите интервал в формате ММ:СС, например 01:15")
    return int(match[1])*60+int(match[2])
