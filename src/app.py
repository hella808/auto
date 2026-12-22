import ui
import team
import logging
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from core import ROOT, Limits, Cancelled
from live import run, post_url
from accounts import resolve
from checked_cache import CheckedCache
from ui import clock_seconds

class App:
    def __init__(self, root):
        self.root = root
        self.jobs=team.Jobs()
        self.batch=False
        self.allowed=frozenset()
        self.profiles = {}
        self.limits = Limits()
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.active = self.closing = False
        ui.build(self, root)
        d = self.directory
        # Контролы, которые блокируются на время работы
        self.controls = (
            self.access_button, self.choose_button, self.wedding_button, self.clear_checked, self.username, self.message, self.photo_toggle, self.profile, self.search,
            self.url, self.count, self.clock, d.update
        )
        self.profile.bind("<<ComboboxSelected>>", self.refresh)
        self.profile.bind("<KeyRelease>", self.refresh)
        self.profile.configure(postcommand=lambda: root.after_idle(self.paint))
        root.after(30000, self.tick)
        self.refresh()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)
        import vault
        try:
            last=vault.settings().get('last','')
        except ValueError as exc:
            messagebox.showwarning('AX_TEAM_AX',str(exc))
            last=''
        if last:
            self.username_var.set('@'+last)
            self.check_username()
        else:
            root.after_idle(lambda:vault.configure(self))
        self.directory.restore()
        self.refresh_cache()

    def refresh_cache(self):
        try:
            text = f"Проверено ранее · {len(CheckedCache())}"
        except RuntimeError:
            text = "Ошибка чтения кэша"
        self.checked_label.configure(text=text)

    def clear_cache(self):
        if self.active:
            return
        if not messagebox.askyesno("Очистить кэш VK?",
                "Удалить все сохранённые ID для всех профилей? Ранее проверенные люди могут снова получить сообщение.",
                parent=self.root, default="no"):
            return
        try:
            CheckedCache.clear()
        except OSError:
            messagebox.showerror("Кэш VK", "Не удалось удалить файл кэша.",parent=self.root)
            return
        self.refresh_cache()
        ui.append(self,"Кэш проверенных VK ID очищен.")

    def pid(self, p):
        return str(p["id"])

    def selected(self):
        val = self.profile.get().strip()
        return self.profiles.get(val) or next(
            (p for p in self.profiles.values() if str(p["id"]) == val), None
        )

    def paint(self):
        try:
            t = self.root.tk
            pop = t.call("ttk::combobox::PopdownWindow", str(self.profile))
            lb = str(pop) + ".f.l"
            for i, (name, p) in enumerate(self.profiles.items()):
                pid = self.pid(p)
                color = ui.MUTED if pid in self.limits.data else ui.FG
                t.call(lb, "itemconfigure", i, "-foreground", color)
        except tk.TclError:
            pass

    def tick(self):
        self.refresh()
        self.root.after(30000, self.tick)

    def refresh(self, *_):
        p = self.selected()
        if not p:
            if not self.active:
                self.button.configure(state="disabled")
            self.info.configure(text="Выберите профиль из списка")
            return
        pid = self.pid(p)
        label = "Обработан" if pid in self.limits.data else "Готов"
        self.info.configure(text=label)
        self.profile.configure(foreground=ui.MUTED if pid in self.limits.data else ui.FG)
        if not self.active:
            self.button.configure(
                state="disabled" if not self.directory.verified else "normal"
            )

    def log(self, line):
        logging.info(line)
        self.events.put(line)

    def recipients(self):
        from tkinter import filedialog
        path=filedialog.askopenfilename(parent=self.root,title='ID пользователей, согласившихся на контакт',filetypes=[('Список VK','*.txt')])
        if not path:return
        try:
            self.allowed=team.read_recipients(path)
            self.choose_button.configure(text=f"Получатели · {len(self.allowed)}")
        except (OSError,ValueError) as e:
            self.allowed=frozenset()
            self.choose_button.configure(text="Получатели · TXT")
            messagebox.showerror("Список",str(e))

    def shared(self):
        if not self.allowed:raise ValueError("Загрузите TXT со списком согласившихся получателей.")
        result=team.Shared(self.allowed)
        result.wedding=self.wedding.get()
        return result

    def start_jobs(self):
        if self.active:return
        try:
            if self.directory.busy or not self.directory.verified:raise ValueError('Обновите список Dolphin')
            available={str(p['id']) for p in self.directory.rows}
            rows=list(self.jobs.rows.values())
            if any(row['id'] not in available for row in rows):raise ValueError('Удалите недоступные профили из очереди')
            msg=self.message.get('1.0','end-1c').strip()
            if not msg:raise ValueError('Введите текст сообщения')
            args=(resolve(self.username.get()),self.deepface_var.get()=='on',msg)
            shared=self.shared()
        except (ValueError,RuntimeError) as e:
            messagebox.showerror('Запуск',str(e))
            return
        self.jobs.stops={r['id']:threading.Event() for r in rows}
        self.jobs.states={r['id']:'В очереди' for r in rows}
        self.batch=True
        self.begin(self.jobs.launch,(rows,self.limits,self.stop,shared,args,self.events))

    def toggle(self):
        if self.active:
            self.stop.set()
            self.status.configure(text="●   Остановка", fg=ui.AMBER)
            self.button.configure(text="Остановка…", state="disabled")
            return
        try:
            p = self.selected()
            if not p:
                raise ValueError("Неизвестный профиль")

            # Количество сообщений: строго 1–20
            try:
                count = int(self.count.get().strip())
            except ValueError:
                raise ValueError("Укажите количество сообщений от 1 до 20")
            if not 1 <= count <= 20:
                raise ValueError("Количество сообщений должно быть от 1 до 20")

            # Интервал между сообщениями (ММ:СС)
            delay = clock_seconds(self.clock.get())

            use_df = (
                getattr(self, "deepface_var", None)
                and self.deepface_var.get() == "on"
            )
            msg = ""
            if getattr(self, "message", None) is not None:
                msg = self.message.get("1.0", "end-1c")

            if not msg.strip():
                raise ValueError("Введите текст сообщения")
            api_key = resolve(self.username.get())
            def safe_event(line):
                self.events.put(line.replace(api_key, "[скрыто]") if isinstance(line, str) else line)
            self.account_status.configure(text="Личный ключ найден", fg=ui.MINT)

            args = (
                post_url(self.url.get()),
                str(p["id"]),
                count,
                delay,
                self.limits,
                self.stop,
                safe_event,
                self.events.put,
                api_key,
                use_df,
                msg,
                self.shared(),
            )
        except (ValueError,RuntimeError) as exc:
            self.check_username()
            messagebox.showerror("Ввод", str(exc))
            return
        self.begin(run, args)

    def check_username(self, *_):
        try:
            resolve(self.username.get())
        except ValueError as exc:
            self.account_status.configure(text=str(exc), fg=ui.AMBER)
            return False
        self.account_status.configure(text="Личный ключ найден", fg=ui.MINT)
        return True

    def begin(self, action, args):
        self.active = True
        self.stop.clear()
        self.button.configure(text="■   Стоп", style="Stop.TButton")
        self.status.configure(text="●   Выполняется", fg=ui.MINT)
        for w in self.controls:
            try:
                w.configure(state="disabled")
            except tk.TclError:
                pass
        threading.Thread(target=self.worker, args=(action, *args), daemon=True).start()

    def worker(self, action, *args):
        try:
            action(*args)
            self.log("Завершено")
        except Cancelled:
            self.log("Остановлено")
        except (ValueError, RuntimeError) as exc:
            self.log("Ошибка · " + str(exc)[:200])
        except Exception as exc:
            self.log(f"Ошибка · {type(exc).__name__}")
        finally:
            self.events.put(None)

    def close(self):
        self.closing = True
        self.stop.set()
        if not self.active:
            self.root.destroy()

    def poll(self):
        while not self.events.empty():
            line = self.events.get()
            if isinstance(line,tuple):
                pid,text=line
                self.jobs.report(pid,text)
                ui.append(self,f"[{pid}] {text}")
                continue
            if isinstance(line, int):
                self.hint.configure(
                    text=f"До следующей анкеты   {line // 60:02d}:{line % 60:02d}",
                    fg=ui.MINT,
                )
                continue
            if line is None:
                self.hint.configure(text="До следующей анкеты   00:00", fg=ui.MUTED)
                self.active = False
                self.batch=False
                self.refresh_cache()
                if self.closing:
                    self.root.destroy()
                    return
                self.button.configure(text="▶   Старт", state="normal", style="Go.TButton")
                self.status.configure(text="●   Готово к запуску", fg=ui.MINT)
                for w in self.controls:
                    try:
                        w.configure(
                            state="readonly" if w is self.profile or w is self.count else "normal"
                        )
                    except tk.TclError:
                        pass
                self.refresh()
            else:
                ui.append(self, line)
                self.refresh()
        self.root.after(100, self.poll)


def main():
    logging.basicConfig(
        handlers=[logging.NullHandler()],
        level=logging.INFO,
        encoding="utf-8",
        format="%(asctime)s %(message)s",
    )
    root = tk.Tk()
    try:
        App(root)
    except Exception as e:
        messagebox.showerror("Ошибка запуска", str(e))
        root.destroy()
    else:
        root.mainloop()

if __name__=="__main__":main()
