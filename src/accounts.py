"""Local account selection. A username is an alias, not Telegram authentication."""
import configparser
import re
from core import ROOT

FILE = None

def normalize(value):
    name = value.strip().removeprefix("@")
    if not re.fullmatch(r"[a-zA-Z0-9_]{1,32}", name):
        raise ValueError("Введите имя Telegram, например @username")
    return name.lower()

def resolve(value, path=None):
    requested = normalize(value)
    if path is None and FILE is None:
        from vault import settings
        key=settings()['users'].get(requested)
        if not key:raise ValueError('Имя не найдено. Откройте «Доступ».')
        return key
    cfg = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    try:
        with (path or FILE).open(encoding="utf-8-sig") as stream:
            cfg.read_file(stream)
    except FileNotFoundError:
        raise ValueError("Создайте telegram-keys.ini по шаблону") from None
    except (OSError, UnicodeError, configparser.Error):
        raise ValueError("Проверьте формат telegram-keys.ini") from None
    if cfg.defaults():
        raise ValueError("Удалите общие настройки DEFAULT")
    users = {}
    for index, row in enumerate(cfg.sections(), 1):
        block = cfg[row]
        if set(block) != {"username", "x-api-key"}:
            raise ValueError(f"Проверьте поля в блоке №{index}")
        alias, key = block["username"].strip(), block["x-api-key"].strip()
        if not alias and not key:
            continue
        if not alias or not re.fullmatch(r"[!-~]+", key):
            raise ValueError(f"Проверьте имя и ключ в блоке №{index}")
        name = normalize(alias)
        if name in users or key in users.values():
            raise ValueError(f"Повтор имени или ключа в блоке №{index}")
        users[name] = key
    if requested not in users:
        raise ValueError("Имя не найдено в telegram-keys.ini")
    return users[requested]
