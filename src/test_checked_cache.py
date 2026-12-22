import io
import json
from pathlib import Path
import tempfile
import threading
from unittest import TestCase
from unittest.mock import Mock, patch
import app
import live
from checked_cache import CheckedCache

class History(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file=Path(temp.name)/'vk_checked.jsonl'
        p=patch('checked_cache.FILE',self.file)
        p.start()
        self.addCleanup(p.stop)

    def simulate(self,events):
        proc=Mock(stdout=io.BytesIO(b''.join(json.dumps(e).encode()+b'\n' for e in events+[{'done':True}])))
        self.limit=Mock()
        logs=[]
        with patch.object(live,'connect',return_value='local'),patch.object(live.subprocess,'Popen',return_value=proc),patch.object(live,'check_phone',return_value=(True,'example')) as api:
            live.run('https://vk.ru/wall-1_2','3',1,0,self.limit,threading.Event(),logs.append,lambda _:None,message='example')
        self.calls=api.call_count
        return [json.loads(c.args[0]) for c in proc.stdin.write.call_args_list][1:]

    def test_restart(self):
        a='https://vk.ru/id1234567890'
        b='https://vk.com/id12'
        self.simulate([dict(next=True,url=a),dict(resolved=True,url=a,owner=''),
            dict(profile=dict(matched_name=True,age=20),url=a,available=True),dict(result=True,url=a)])
        self.assertEqual(len(CheckedCache()),1)
        replies=self.simulate([dict(next=True,url='https://m.vk.com/id1234567890/?from=feed'),
            dict(next=True,url=b),dict(resolved=True,url=b,owner='id12'),
            dict(profile=dict(matched_name=True,age=32),url=b,available=True),
            dict(result=True,url=b,sent=True)])
        self.assertEqual(replies,[{'cached':True},{'open':True},{'cached':False},{'chat':True}])
        self.assertEqual(self.calls,1)
        self.limit.save.assert_called_once_with('3',True)
        self.assertEqual(len(CheckedCache()),2)

    def test_redirect(self):
        CheckedCache().remember('id44')
        url='https://vk.ru/User.One'
        self.assertEqual(self.simulate([dict(next=True,url=url),dict(resolved=True,url=url,owner='id44')]),
                         [{'open':True},{'cached':True}])
        self.assertTrue(CheckedCache().seen('https://vk.com/user.one'))
        self.assertEqual(len(CheckedCache()),1)
        self.assertEqual(self.calls,0)
        self.limit.save.assert_not_called()

    def test_load_failed(self):
        url='https://vk.ru/id42'
        self.simulate([dict(next=True,url=url),dict(result=True,url=url)])
        self.assertFalse(CheckedCache().seen(url))

    def test_clear(self):
        CheckedCache().remember('id10')
        token=self.file.with_name('telegram-keys.ini')
        token.write_text('unchanged')
        a=app.App.__new__(app.App)
        a.root=Mock()
        a.checked_label=Mock()
        a.active=True
        with patch('app.messagebox.askyesno',side_effect=[False,True]) as ask,patch('ui.append'):
            a.clear_cache()
            ask.assert_not_called()
            a.active=False
            a.clear_cache()
            self.assertTrue(CheckedCache().seen('id10'))
            a.clear_cache()
            self.assertFalse(CheckedCache().seen('id10'))
            self.assertEqual(token.read_text(),'unchanged')

    def test_corrupt(self):
        self.file.write_text('broken')
        self.assertRaises(RuntimeError,CheckedCache)
        CheckedCache.clear()
        self.assertEqual(len(CheckedCache()),0)
