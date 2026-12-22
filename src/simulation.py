"""Локальный таймер. Модуль не получает ссылку, текст и ключи."""
import time
import math
from core import pause

def run(pid,count,delay,limits,event,log,tick):
    log(f"Симуляция · профиль {pid} · шагов {count}")
    for i in range(count):
        pause(event)
        if len(limits.recent(pid))>=20:
            log("Лимит исчерпан")
            return
        end=time.monotonic()+delay
        while (left:=end-time.monotonic())>0:
            tick(math.ceil(left))
            pause(event,min(1,left))
        tick(0)
        pause(event)
        limits.save(pid,True)
        log(f"Симуляция · шаг {i+1} из {count}")
