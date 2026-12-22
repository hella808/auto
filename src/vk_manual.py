"""Single-profile, user-initiated lookup. No access to ParticipantLab events."""
import http.client
import json
import re
import secrets

def profile(text):
    m = re.fullmatch(r'(?:(?:https?://)?(?:(?:www|m)\.)?vk\.(?:ru|com)/)?(id[1-9][0-9]{0,18})/?(?:[?#][^\s]*)?', text.strip(), re.I)
    return m[1].lower() if m else ''

class Notice(Exception):
    pass

def request(key, uid='', token=''):
    headers={'X-Api-Key':key}
    body=None
    if uid:
        headers.update({'Content-Type':'application/json','Idempotency-Key':token})
        body=json.dumps({'type':'vk','query':uid}).encode()
    conn=http.client.HTTPSConnection('gs-api.arnoldtokenbot.app',timeout=30)
    try:
        conn.request('POST' if uid else 'GET','/api/external/'+('social' if uid else 'me'),body,headers)
        response=conn.getresponse()
        raw=response.read(65537)
        code=response.status
    finally:
        conn.close()
    if code!=200:
        detail=''
        try:
            obj=json.loads(raw)
            msg=obj.get('message') or obj.get('detail') or obj.get('status')
            if isinstance(msg,str):
                detail=' '.join(msg.replace(key,'[скрыто]').split())[:180]
        except (ValueError,AttributeError):
            pass
        text={401:'Проверьте ключ.',403:'Нет доступа.',409:'Конфликт запроса.',429:'Лимит запросов.'}
        raise Notice(('Поиск' if uid else 'Проверка ключа')+f' · HTTP {code} '+text.get(code,'')+'\n'+detail)
    obj=json.loads(raw)
    if not isinstance(obj,dict) or len(raw)>65536:
        raise ValueError()
    return obj

class Manual:
    def __init__(self):
        self.pending={}

    def run(self,key,text,search):
        key=key.strip()
        if not re.fullmatch(r'[!-~]+',key):
            raise Notice('Введите личный ключ без пробелов.')
        uid=profile(text)
        if search and not uid:
            raise Notice('Введите ссылку вида vk.ru/id123 или числовой ID с префиксом id.')
        pair=key,uid
        if not search or pair not in self.pending:
            data=request(key)
            if data.get('phones') is not True:
                raise Notice('Проверьте право на получение номеров.')
            left=data.get('remaining','')
            if left is not None:
                if type(left) is not int:
                    raise Notice('Сервис не подтвердил остаток запросов.')
                if left<=0:
                    raise Notice('Лимит исчерпан.')
            if not search:
                return 'Ключ действителен. '+('Без лимита.' if left is None else f'Осталось запросов — {left}.')
            self.pending[pair]=secrets.token_hex(16)
        for attempt in range(2):
            try:
                data=request(key,uid,self.pending[pair])
                break
            except (OSError,http.client.HTTPException):
                if attempt:
                    raise Notice('Связь прервана. Повторите с теми же данными в этом окне, чтобы сохранить идентификатор запроса.')
        status=data.get('status')
        messages={'busy':'Клиент занят. Попробуйте позже.','already_checked':'Клиент проверялся ранее.',
                  'not_found':'Номер не найден.','quota':'Лимит исчерпан.','denied':'Нет доступа.'}
        if status in messages:
            del self.pending[pair]
            return messages[status]
        if status!='found':
            raise Notice('Неизвестный ответ сервиса.')
        if data.get('repeat') is True:
            del self.pending[pair]
            return messages['already_checked']
        numbers=data.get('phones')
        if not isinstance(numbers,list) or not numbers or not all(isinstance(n,str) and re.fullmatch(r'[+0-9 ()-]{5,32}',n) for n in numbers):
            raise Notice('Сервис не вернул корректный список номеров.')
        del self.pending[pair]
        return '\n'.join(numbers)

