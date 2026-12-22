"""Проверка VK ID через сторонний API (gs-api.arnoldtokenbot.app).
Принимает числовые idXXXX и короткие имена (screen name) из адресной строки.
Никогда не бросает исключения наружу — всегда возвращает (ok, detail)."""
import http.client
import json
import re
import secrets
import traceback
from urllib.parse import urlsplit

def extract_id(url_or_id: str) -> str:
    """
    Берёт идентификатор из ссылки или строки:
      https://vk.com/id123456  -> id123456
      https://vk.com/durov     -> durov
      id123456                 -> id123456
      durov                    -> durov
    """
    text = (url_or_id or "").strip()
    if not text:
        return ""
    # Убрать query/fragment
    if "://" in text or text.startswith("vk.com") or text.startswith("vk.ru"):
        if "://" not in text:
            text = "https://" + text
        try:
            path = urlsplit(text).path.strip("/")
        except Exception:
            path = text
        # Первый сегмент пути
        slug = path.split("/")[0].split("?")[0].strip()
    else:
        slug = text.split("/")[0].split("?")[0].strip()
    # Допустимые символы VK: буквы, цифры, точка, подчёркивание
    if re.fullmatch(r"[A-Za-z0-9._]{2,64}", slug):
        # отсекаем служебные пути
        if re.fullmatch(r"(?:club|public|event|wall|photo|video|likes|feed|friends|im|login|settings|groups|search)\d*", slug, re.I):
            return ""
        return slug.lower() if slug.lower().startswith("id") and slug[2:].isdigit() else slug
    return ""

def _request(key: str, uid: str = "", token: str = ""):
    headers = {"X-Api-Key": key}
    body = None
    if uid:
        headers.update({
            "Content-Type": "application/json",
            "Idempotency-Key": token,
        })
        body = json.dumps({"type": "vk", "query": uid}).encode()
    conn = http.client.HTTPSConnection("gs-api.arnoldtokenbot.app", timeout=30)
    try:
        path = "/api/external/" + ("social" if uid else "me")
        conn.request("POST" if uid else "GET", path, body, headers)
        response = conn.getresponse()
        raw = response.read(65537)
        code = response.status
    finally:
        conn.close()

    parsed = None
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            parsed = None
    except (ValueError, TypeError):
        parsed = None
    return code, raw, parsed

def check_phone(key: str, vk_id_or_url: str):
    """
    Всегда возвращает (ok: bool, detail: str).
      ok=True  -> detail = телефоны
      ok=False -> detail = причина пропуска
    """
    try:
        key = (key or "").strip()
        if not re.fullmatch(r"[!-~]+", key):
            return False, "Нет API-ключа · проверка номера пропущена"

        uid = extract_id(vk_id_or_url)
        if not uid:
            return False, f"Не удалось извлечь ID из {vk_id_or_url!r}"

        try:
            code, raw, data = _request(key)
        except (OSError, http.client.HTTPException, TimeoutError) as e:
            return False, f"API недоступен (проверка ключа) · {type(e).__name__}: {e}"

        if code != 200:
            detail = ""
            if data:
                msg = data.get("message") or data.get("detail") or data.get("status")
                if isinstance(msg, str):
                    detail = " ".join(msg.replace(key, "[скрыто]").split())[:200]
            texts = {401: "неверный ключ", 403: "нет доступа", 409: "конфликт", 429: "лимит"}
            return False, f"API HTTP {code} ({texts.get(code, 'ошибка')}) · {detail or raw[:120]!r}"

        if not data:
            return False, f"API вернул не JSON · {raw[:120]!r}"
        if data.get("phones") is not True:
            return False, f"Нет права на получение номеров · ответ: {data}"
        left = data.get("remaining")
        if left is not None:
            if type(left) is not int:
                return False, f"Сервис не подтвердил остаток · remaining={left!r}"
            if left <= 0:
                return False, "Лимит запросов API исчерпан"

        token = secrets.token_hex(16)
        try:
            code, raw, data = _request(key, uid, token)
        except (OSError, http.client.HTTPException, TimeoutError) as e:
            return False, f"API недоступен (поиск {uid}) · {type(e).__name__}: {e}"

        if code != 200:
            detail = ""
            if data:
                msg = data.get("message") or data.get("detail") or data.get("status")
                if isinstance(msg, str):
                    detail = " ".join(msg.replace(key, "[скрыто]").split())[:200]
            texts = {401: "неверный ключ", 403: "нет доступа", 409: "конфликт", 429: "лимит"}
            return False, f"API HTTP {code} ({texts.get(code, 'ошибка')}) при поиске {uid} · {detail or raw[:120]!r}"

        if not data:
            return False, f"API вернул не JSON при поиске {uid} · {raw[:120]!r}"

        status = data.get("status")
        messages = {
            "busy": "Клиент занят. Попробуйте позже.",
            "already_checked": "Клиент проверялся ранее.",
            "not_found": "Номер не найден.",
            "quota": "Лимит исчерпан.",
            "denied": "Нет доступа.",
        }
        if status in messages:
            return False, messages[status]
        if status != "found":
            return False, f"Неизвестный status={status!r} · ответ: {data}"
        if data.get("repeat") is True:
            return False, "Клиент проверялся ранее."

        numbers = data.get("phones")
        if not isinstance(numbers, list) or not numbers or not all(
            isinstance(n, str) and re.fullmatch(r"[+0-9 ()-]{5,32}", n) for n in numbers
        ):
            return False, f"Сервис не вернул корректный список номеров · phones={numbers!r}"

        return True, "\n".join(numbers)
    except Exception as e:
        tb = traceback.format_exc(limit=3)
        return False, f"Внутренняя ошибка проверки номера · {type(e).__name__}: {e}\n{tb}"
