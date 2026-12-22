"""One local, append-only list of VK identifiers, independent of send counts."""
import json
import base64
import vault
import os
import re
from urllib.parse import urlsplit
from core import ROOT

FILE = ROOT / 'checked.dpapi'

def identity(value):
    if not isinstance(value, str):
        return ''
    value = value.strip().lower()
    if '://' in value:
        try:
            u = urlsplit(value)
        except ValueError:
            return ''
        if u.scheme not in ('http','https') or not re.fullmatch(r'(?:(?:www|m)\.)?vk\.(com|ru)',u.netloc):
            return ''
        value = u.path.strip('/')
    if not re.fullmatch(r'[a-z0-9_.]{2,64}',value):
        return ''
    if value in {'feed','im','login','auth','settings','groups','friends','search','join','captcha','challenge','away.php','..'}:
        return ''
    if re.fullmatch(r'(?:public|club|event)\d+',value):
        return ''
    return value

class CheckedCache:
    def __init__(self,path=None):
        self.path=path or FILE
        self.index={}
        try:
            with self.path.open(encoding='utf-8') as stream:
                for line in stream:
                    if not line.strip():
                        continue
                    if self.path.suffix=='.dpapi':
                        line=vault.transform(base64.b64decode(line.strip(),validate=True),True)
                    keys=json.loads(line)
                    if not isinstance(keys,list) or not keys or not all(k and identity(k)==k for k in keys):
                        raise ValueError()
                    self._merge(set(keys))
        except FileNotFoundError:
            pass
        except (ValueError,TypeError,OSError) as exc:
            raise RuntimeError('Не удалось прочитать кэш VK. Проверьте checked.dpapi или очистите кэш.') from exc

    def _merge(self,keys):
        group=set(keys)
        for k in keys:
            group.update(self.index.get(k,()))
        for k in group:
            self.index[k]=group

    def __len__(self):
        return len({id(group) for group in self.index.values()})

    def seen(self,*values):
        return any(identity(v) in self.index for v in values)

    def remember(self,*values):
        keys={identity(v) for v in values}-{''}
        if not keys or all(keys<=self.index.get(k,set()) for k in keys):
            return
        try:
            with self.path.open('a',encoding='utf-8') as out:
                line=json.dumps(sorted(keys))
                if self.path.suffix=='.dpapi':
                    line=base64.b64encode(vault.transform(line.encode())).decode('ascii')
                out.write(line+'\n')
                out.flush()
                os.fsync(out.fileno())
        except OSError as exc:
            raise RuntimeError('Не удалось сохранить кэш VK. Проверьте доступ к папке.') from exc
        self._merge(keys)

    @staticmethod
    def clear(path=None):
        (path or FILE).unlink(missing_ok=True)
