"""Сначала кнопка сообщения, затем фильтры. Оценка возраста — опционально."""
import base64
import math
def estimate(raw):
    from photo import analyze_bytes
    return analyze_bytes(raw)

def screen(profile, available, evaluate, use_deepface=True):
    if not available:
        return 'skip', 'Пропуск · нет доступной кнопки сообщения'
    reason = evaluate(profile)
    if not reason.startswith('Подходит'):
        return 'skip', reason
    has_age = bool(profile.get('birth') or str(profile.get('age', '')).strip().isdecimal())
    if has_age:
        return 'chat', reason
    # Возраста нет
    if use_deepface:
        return 'photo', ''
    return 'skip', 'Пропуск · возраст не указан (оценка возраста выключена)'

def by_photo(image=None, images=None):
    photos = []
    if images and isinstance(images, list):
        photos = [p for p in images if p]
    elif image:
        photos = [image]
    if not photos:
        return 'skip', 'Проверить вручную · фото на странице не найдены'

    last_err = ''
    for i, b64 in enumerate(photos):
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception as e:
            last_err = f'base64 битый · {e}'
            continue
        try:
            result = estimate(raw)
        except Exception as e:
            last_err = f'{type(e).__name__}: {e}'
            continue
        faces = result.get('faces', 0)
        if faces == 0:
            last_err = 'лицо не найдено'
            continue
        if faces != 1:
            last_err = 'несколько лиц'
            continue
        try:
            age = float(result['age'])
            if not math.isfinite(age) or not 0 <= age <= 120:
                raise ValueError()
            age = math.floor(age + 0.5)
        except Exception:
            last_err = 'возраст не определён'
            continue
        device = result.get('device') or 'CPU'
        note = f' · по фото #{i+1} около {age} лет · {device}'
        if 25 <= age <= 59:
            return 'chat', 'Подходит' + note
        return 'skip', 'Не подходит' + note

    return 'skip', 'Проверить вручную · ' + (last_err or 'лицо не найдено ни на одном фото')

def photo_decision(images,decision,reason,wedding):
    if not wedding:
        return by_photo(images=images)
    if not images:
        return ('chat',reason) if decision=='chat' else ('skip','Нет аватара для оценки возраста')
    try:
        result=estimate(base64.b64decode(images[0],validate=True))
    except Exception:
        return 'skip','Анализ фото недоступен'
    if result.get('wedding'):
        return 'skip','Возможное свадебное фото · два лица и контрастная одежда'
    if decision=='chat':
        return 'chat',reason
    if result.get('faces')!=1:
        return 'skip','На аватаре нет одного различимого лица'
    age=math.floor(float(result['age'])+.5)
    return ('chat' if 25<=age<=59 else 'skip'), f'Оценка возраста · {age}'
