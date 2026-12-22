import json, re, subprocess, threading, queue, time, math
from urllib.parse import urlsplit, parse_qs
from dolphin import connect
from screening import screen, photo_decision
from core import HERE, pause, Cancelled
from filters import evaluate, norm
from phone_api import check_phone
from checked_cache import CheckedCache,identity
from team import SAVE_LOCK,PHOTO_SLOT

def post_url(value):
    s=value.strip()
    u=urlsplit(s if '://' in s else 'https://'+s)
    if u.scheme in ('https','http') and re.fullmatch(r'(?:(?:www|m)\.)?vk\.(com|ru)',u.netloc.lower()):
        target=u.path.strip('/')
        if not target.startswith('wall'):
            target=parse_qs(u.query).get('w',[target])[0].split('?')[0]
        if re.fullmatch(r'wall-?[1-9][0-9]*_[1-9][0-9]*',target):
            return 'https://vk.'+u.hostname.split('.')[-1]+'/'+target
    raise ValueError('Вставьте ссылку на запись VK вида https://vk.com/wall-123_456')

def verdict(data):
    if data.get('error'):
        return 'Проверить вручную · '+data['error']
    p=dict(data)
    for key in ('sex','country','city','job','age','family'):
        if norm(p.get(key)) in ('','не указан','не указана','не указано','скрыто','скрыта','скрыт','—','-','нет данных'):
            p[key]=''
    try:
        status,details=evaluate(p,partial=True)
    except ValueError:
        return 'Проверить вручную · ошибка в возрасте или дате'
    info=details.replace('\nФото не выбрано','').replace('\n',' · ')
    return status+' · '+info

def run(url,pid,count,delay,limits,event,log,tick,api_key="",use_deepface=True,message="",shared=None):
    url=post_url(url)
    if not 1<=count<=20:raise ValueError("Укажите от 1 до 20 сообщений")
    if not message.strip():raise ValueError("Введите текст сообщения")
    log(f"Старт · запись {url} · лимит · {count} попыток · Анализ фото {'вкл' if use_deepface else 'выкл'}")
    cache=shared if shared is not None else CheckedCache()
    wedding=bool(getattr(shared,"wedding",False))
    endpoint=connect(pid,True,event,log)
    log("Подключение к Dolphin установлено")
    script = HERE / "vk.cjs"
    if not script.is_file():
        raise RuntimeError(f"Не найден файл скрипта: {script}")
    bundled = HERE / "node" / "node.exe"
    if bundled.is_file():
        node_cmd = str(bundled)
    else:
        node_cmd = "node"
    log(f"Запуск Node · {node_cmd}")
    try:
        proc = subprocess.Popen(
            [node_cmd, str(script)],
            cwd=str(HERE),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except FileNotFoundError:
        raise RuntimeError(
            "Не найден Node.js (node.exe). Установите с https://nodejs.org/ "
            "и отметьте Add to PATH, либо положите node\\node.exe рядом со скриптами. "
            f"Искали: {bundled} и команду 'node' в PATH."
        ) from None
    inbox=queue.Queue()
    def read():
        for line in proc.stdout:inbox.put(line)
        inbox.put(None)
    threading.Thread(target=read,daemon=True).start()
    def send(obj):
        proc.stdin.write((json.dumps(obj)+'\n').encode())
        proc.stdin.flush()

    n = sent = cached = uncertain = 0
    aliases = []
    cacheable = False
    def finish_check(reply):
        pause(event)
        if cacheable:
            cache.remember(*aliases)
        send(reply)

    pending = False
    def check_contact():
        nonlocal decision,reason,skipped_api
        pause(event)
        log("Проверяю доступность контакта")
        try:
            ok,detail=check_phone(api_key,last_profile_url)
        except Exception:
            ok,detail=False,"Сервис недоступен"
        if ok:
            log("Контакт найден · открываю диалог")
            finish_check({'chat':True})
        else:
            decision='skip'
            skipped_api+=1
            reason="Пропуск · "+detail
            finish_check({'skip':True})

    skipped_filter = skipped_api = skipped_photo = skipped_other = 0
    decision = reason = None
    last_profile_url = ""

    try:
        send(dict(endpoint=endpoint,url=url,count=count,message=message or "",allowed=sorted(shared.allowed) if shared else [],wedding=wedding))
        while True:
            pause(event)
            try:
                line = inbox.get(timeout=.2)
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError('Соединение прервано. Проверьте Node.js, Playwright и Dolphin.')
            msg = json.loads(line)
            if 'error' in msg:
                raise RuntimeError(msg['error'])
            if 'log' in msg:
                log(msg['log'])
            if 'done' in msg:
                log("-" * 40)
                log(f"Отправлено {sent}/{count} · просмотрено анкет {n}")
                if uncertain:
                    log(f"Без подтверждения · {uncertain}. Повторных отправок нет.")
                log(f"Использовано попыток · {sent+uncertain}/{count} · осталось {count-sent-uncertain}")
                log(f"  уже проверены ранее · {cached}")
                log(f"  пропуск по фильтрам  · {skipped_filter}")
                log(f"  пропуск по API       · {skipped_api}")
                log(f"  пропуск по аватару   · {skipped_photo}")
                log(f"  прочие пропуски      · {skipped_other}")
                log("-" * 40)
                return
            if 'next' in msg:
                if pending or sent+uncertain >= count:
                    raise RuntimeError('Нарушена последовательность проверки анкет')
                if shared:shared.release(pid)
                aliases = [msg['url']]
                cacheable = False
                if (not shared.claim(pid,aliases) if shared else cache.seen(*aliases)):
                    cached += 1
                    log(f"Пропуск · уже проверено · {aliases[0]}")
                    send({'cached':True})
                    continue
                if n and delay > 0:
                    end = time.monotonic() + delay
                    while (left := end - time.monotonic()) > 0:
                        tick(math.ceil(left))
                        pause(event, min(1, left))
                    tick(0)
                pause(event)
                pending = True
                n += 1
                decision,reason = None,"Анкета недоступна или повторяется"
                log(f"Анкета №{n} · подтверждено {sent}/{count} · без подтверждения {uncertain}")
                send({'open': True})
            if 'resolved' in msg:
                if not pending:
                    raise RuntimeError('Неожиданный адрес анкеты')
                aliases.extend([msg.get('url'),msg.get('owner')])
                if (not shared.claim(pid,aliases) if shared else cache.seen(*aliases)):
                    if not shared:cache.remember(*aliases)
                    pending = False
                    cached += 1
                    log(f"Пропуск · уже проверено по ID · {aliases[0]}")
                    send({'cached':True})
                else:
                    send({'cached':False})
                continue
            if 'profile' in msg:
                aliases.append(msg.get('url'))
                cacheable = not msg['profile'].get('error') or not msg.get('available')
                last_profile_url = msg.get('url', '')
                log(f"  [№{n}] Загружена анкета · {last_profile_url}")
                decision, reason = screen(msg['profile'], msg['available'], verdict, use_deepface=use_deepface)

                if decision in ('chat','photo') and wedding:
                    send({'photo':True})
                    continue
                if decision == 'skip':
                    skipped_filter += 1
                    log(f"  x Фильтр · {reason}")
                    pause(event)
                    finish_check({'skip': True})
                elif decision == 'photo':
                    log("  · Возраст не указан · снимаю аватар для оценки")
                    pause(event)
                    send({'photo': True})
                elif decision == 'chat':
                    check_contact()
                else:
                    pause(event)
                    send({decision: True})

            elif 'image' in msg or 'images' in msg:
                images = msg.get('images') or []
                single = msg.get('image')
                if single and not images:
                    images = [single]
                log(f"  · Получено фото · {len(images)} шт. · оцениваю возраст")
                with PHOTO_SLOT:
                    pause(event)
                    decision, reason = photo_decision(images,decision,reason,wedding)
                if decision == 'chat':
                    check_contact()
                else:
                    skipped_photo += 1
                    log(f"  x Аватар · {reason}")
                    pause(event)
                    finish_check({'skip': True})

            elif 'result' in msg:
                if not pending:
                    raise RuntimeError("Повтор результата · остановка")
                pending = False
                if msg.get('uncertain'):
                    if decision!='chat' or sent+uncertain>=count or msg.get('sent'):
                        raise RuntimeError("Неожиданный результат отправки")
                    uncertain += 1
                    log(f"Попытка {sent+uncertain}/{count} · без подтверждения, повтор отключён · {msg.get('url','')}")
                    log(f"Подтверждено {sent} · без подтверждения {uncertain} · осталось {count-sent-uncertain}")
                    continue
                if msg.get('sent') is True:
                    if decision!='chat' or sent+uncertain>=count:
                        raise RuntimeError("Неожиданный результат отправки")
                    sent += 1
                    log(f"Отправлено {sent}/{count} · {msg.get('url','')}")
                    with SAVE_LOCK:limits.save(pid, True)
                    reason = (reason or "") + ' · сообщение отправлено'
                elif msg.get('opened'):
                    skipped_other += 1
                    reason = 'Диалог открыт без отправки'
                elif decision is None:
                    skipped_other += 1
                elif decision == 'chat':
                    skipped_other += 1
                    reason = 'Пропуск · не удалось открыть диалог или набрать текст'
                    log(f"  x Не удалось написать · {msg.get('url','')}")
                log(f"  Итог по анкете · {reason}")
    finally:
        if shared:shared.release(pid)
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()
