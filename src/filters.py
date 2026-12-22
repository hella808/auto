"""Фильтры анкеты: пол, семья, город, работа, возраст, фото."""
from __future__ import annotations

import re
from datetime import date

# Города/регионы, которые исключаем (нормализованные через norm)
EXCLUDED = set(
    "донецк|луганск|мариуполь|мелитополь|бердянск|херсон|запорожье|макеевка|горловка|"
    "алчевск|геническ|энергодар|новая каховка|лисичанск|северодонецк".split("|")
)

STOP = re.compile(
    r"\b(?:безработн|(?:временно\s+)?не\s+работа(?:[юе]|ющ)|временно\s+не\s+работающ|"
    r"инвалид|с инвалидностью|младше\s+25|уборщиц|домохозяйк|дворник|"
    r"(?:работ\w*\s+)?в столовой|столовая\b|доярк|декрет|пенсионер|на пенсии)",
    re.I,
)

# Только эти статусы — отказ. Остальное (не замужем, в поиске, не указан, всё сложно, …) — в работу.
FAMILY_BLOCK = re.compile(
    r"^(?:замужем|помолвлена|обручена|"
    r"(?:в\s+)?гражданском\s+браке|гражданский\s+брак|"
    r"замуж|муж\b|есть\s+муж|"
    r"в\s+браке|официально\s+замужем)\b",
    re.I,
)

FEMALE = frozenset({"f", "female", "1", "женщина", "женский", "ж"})


def norm(text) -> str:
    return " ".join(str(text or "").casefold().replace("ё", "е").split())


def age_of(p) -> int | None:
    birth = str(p.get("birth") or "").strip()
    if birth:
        try:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", birth):
                d = date.fromisoformat(birth)
                now = date.today()
                age = now.year - d.year - ((now.month, now.day) < (d.month, d.day))
                if 0 < age < 120:
                    return age
        except ValueError:
            pass
    raw = str(p.get("age") or "").strip()
    if raw.isdecimal():
        age = int(raw)
        if 0 < age < 120:
            return age
    return None


def evaluate(p, photo=None, partial=False):
    """Вернуть (статус, детали). Статус: Подходит | Не подходит | Проверить вручную."""
    reasons = []
    review = []
    age = age_of(p)

    # Пол
    if partial:
        if not p.get("sex"):
            if not p.get("matched_name"):
                review.append("пол")
    else:
        if norm(p.get("sex")) not in FEMALE:
            reasons.append("пол не указан как женский")

    # Семейное положение: пишем всем, кроме замужем/помолвлена/гражданский брак
    status = norm(p.get("family"))
    if status and FAMILY_BLOCK.search(status):
        reasons.append("семейное положение")

    # Страна
    country = norm(p.get("country"))
    if country and country not in ("", "россия", "рф", "russian federation", "russia"):
        # пустая страна — ок; явная не-РФ — отказ
        if country not in ("не указана", "скрыта", "скрыто", "нет данных"):
            reasons.append("страна вне РФ или неизвестна")

    # Город
    city_raw = str(p.get("city") or "")
    city = norm(re.sub(r"^(?:г\.|г |город )", "", city_raw, flags=re.I))
    city = norm(re.sub(r"^(?:город\s+|г\.\s*|г\s+)", "", city, flags=re.I))
    if city:
        parts = [norm(x) for x in re.split(r"[,/]", city) if norm(x)]
        if any(part in EXCLUDED or any(ex in part for ex in EXCLUDED) for part in parts):
            reasons.append("город исключён")
    else:
        # город отсутствует — для partial можно мягко, иначе тоже отмечаем
        if not partial:
            review.append("город отсутствует или исключён")

    # Работа / стоп-слова
    job = norm(p.get("job"))
    if job and STOP.search(job):
        reasons.append("стоп-лист")

    info = []
    info.append("Анкета · " + (str(p.get("url") or p.get("slug") or "")[:80]))

    # Возраст
    if age is None:
        if photo is None and not partial:
            review.append("возраст не указан")
            info.append("нужен возраст или дата рождения")
    else:
        if not (25 <= age <= 59):
            reasons.append("возраст вне 25–59")

    if p.get("name_filtered"):
        reasons.append("отбор по имени")

    # Фото-оценка (если передали результат FaceLab / photo)
    if photo is not None:
        if isinstance(photo, dict) and photo.get("error"):
            review.append("фото не проверено")
        elif isinstance(photo, dict):
            faces = photo.get("faces")
            if faces == 0:
                info.append("Лицо не найдено. Использован возраст анкеты.")
            elif faces and faces != 1:
                review.append("на снимке несколько лиц")
            else:
                pa = photo.get("age")
                if pa is not None:
                    try:
                        pa = float(pa)
                        info.append(f"Оценка по фото · около {int(pa)} лет")
                        if age is not None and abs(pa - age) >= 10:
                            review.append("возраст по фото расходится с анкетой")
                        # если возраста в анкете нет — берём по фото
                        if age is None and 25 <= pa <= 59:
                            age = int(pa)
                        elif age is None and not (25 <= pa <= 59):
                            reasons.append("возраст вне 25–59")
                    except (TypeError, ValueError):
                        review.append("фото не проверено")
                else:
                    review.append("фото не проверено")
        else:
            info.append("Фото не выбрано")

    if reasons:
        info.append("Не пройдены проверки · " + ", ".join(reasons))
    if review:
        info.append("Уточнить · " + ", ".join(review))

    if reasons:
        status = "Не подходит"
    elif review:
        status = "Проверить вручную"
    else:
        status = "Подходит"

    return status, "\n".join(info)
