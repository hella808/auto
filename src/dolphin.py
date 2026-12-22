"""Проверка соединения с выбранным профилем. Вкладки не открываются."""
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError
from core import HERE,pause

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def local_json(url,timeout):
    with build_opener(ProxyHandler({}),NoRedirect).open(url,timeout=timeout) as f:
        return json.load(f)

def active_endpoint(pid):
    base=os.environ.get("APPDATA")
    if not base:return None
    marker=Path(base)/"dolphin_anty"/"browser_profiles"/pid/"data_dir"/"DevToolsActivePort"
    try:
        lines=marker.read_text(encoding="utf-8").splitlines()
        port=int(lines[0])
        if not 1<=port<=65535 or not re.fullmatch(r"/devtools/browser/[a-zA-Z0-9-]+",lines[1]):
            return None
        info=local_json(f"http://127.0.0.1:{port}/json/version",2)
        ws=urlsplit(info["webSocketDebuggerUrl"])
        if ws.port==port and ws.path==lines[1]:
            return f"ws://127.0.0.1:{port}"+lines[1]
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        return None

def check_cdp(endpoint):
    node=HERE/"node/node.exe"
    if node.exists():
        result=subprocess.run([str(node),str(HERE/"probe.cjs"),endpoint],cwd=HERE,
            creationflags=subprocess.CREATE_NO_WINDOW,timeout=16,capture_output=True)
        if result.returncode:raise RuntimeError("Не удалось подключиться к CDP")
    else:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            if not pw.chromium.connect_over_cdp(endpoint,timeout=10000).contexts:
                raise RuntimeError("Нет контекста браузера")

def connect(pid,launch,event,log):
    if not re.fullmatch("[0-9]+",pid):raise ValueError("Проверьте ID профиля")
    pause(event)
    log("Dolphin · проверка профиля "+pid)
    endpoint=active_endpoint(pid)
    if not endpoint:
        if not launch:
            raise RuntimeError("Нет активного порта CDP. Используйте «Запустить и проверить».")
        pause(event)
        log("Dolphin · запрос запуска с автоматизацией")
        try:
            result=local_json(f"http://127.0.0.1:3001/v1.0/browser_profiles/{pid}/start?automation=1",45)
        except HTTPError as e:
            raise RuntimeError(f"Dolphin HTTP {e.code}. Проверьте вход и доступ к автоматизации.") from None
        except (OSError,ValueError):
            raise RuntimeError("Проверьте приложение Dolphin и порт 3001 в Health.") from None
        data=result.get("data") or result
        port=(data.get("automation") or {}).get("port") or data.get("port")
        if result.get("success") is not False and str(port).isdecimal() and 1<=int(port)<=65535:
            endpoint=f"http://127.0.0.1:{int(port)}"
        else:endpoint=active_endpoint(pid)
        if not endpoint:raise RuntimeError("Порт CDP не получен")
    pause(event)
    return endpoint

def probe(pid,launch,event,log):
    endpoint=connect(pid,launch,event,log)
    check_cdp(endpoint)
    pause(event)
    log("Dolphin · подключение проверено, профиль оставлен открытым")
