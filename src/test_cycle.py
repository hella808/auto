import io
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import threading
from unittest import TestCase
from unittest.mock import patch, Mock
import live

class Cycle(TestCase):
    def simulate(self, outcomes, target):
        events=[]
        for i,outcome in enumerate(outcomes):
            url=f'https://vk.ru/id{i+1}'
            events.append(dict(next=True,url=url))
            if outcome!='missing':
                events.append(dict(profile=dict(age=33,matched_name=True),available=outcome!='blocked',url=url))
            events.append(dict(result=True,url=url,opened=outcome in ('sent','opened'),sent=outcome=='sent',uncertain=outcome=='unknown'))
        events.append(dict(done=True))
        proc=Mock(stdout=io.BytesIO(b''.join(json.dumps(e).encode()+b'\n' for e in events)))
        self.limit=Mock()
        self.logs=[]
        with TemporaryDirectory() as temp,patch('checked_cache.FILE',Path(temp)/'test.jsonl'),patch.object(live,'connect',return_value='local'),patch.object(live.subprocess,'Popen',return_value=proc),patch.object(live,'check_phone',return_value=(True,'example')):
            live.run('https://vk.ru/wall-1_2','1',target,0,self.limit,threading.Event(),self.logs.append,lambda _:None,message='example')
        self.commands=[json.loads(c.args[0]) for c in proc.stdin.write.call_args_list]
    def test_endpoints(self):
        for target in (1,20):
            self.simulate(['blocked','opened','missing']+['sent']*target,target)
            self.assertEqual(self.limit.save.call_count,target)
            self.assertIn(f'Отправлено {target}/{target} · просмотрено анкет {target+3}',self.logs)
    def test_exhausted(self):
        self.simulate(['blocked','sent','missing'],5)
        self.assertIn('Отправлено 1/5 · просмотрено анкет 3',self.logs)
        self.assertEqual(self.limit.save.call_count,1)
    def test_uncertain(self):
        self.simulate(['unknown'],1)
        self.limit.save.assert_not_called()
        self.assertIn('Без подтверждения · 1. Повторных отправок нет.',self.logs)
        self.assertEqual(self.commands.count({'chat':True}),1)
    def test_continue_after_unknown(self):
        self.simulate(['unknown','blocked','sent'],2)
        self.assertEqual(self.limit.save.call_count,1)
        self.assertEqual(self.commands.count({'chat':True}),2)
        self.assertIn('Отправлено 1/2 · просмотрено анкет 3',self.logs)
    def test_unknown_reserves_slot(self):
        with self.assertRaisesRegex(RuntimeError,'последовательность'):
            self.simulate(['unknown','sent'],1)
        self.limit.save.assert_not_called()
    def test_overrun(self):
        with self.assertRaisesRegex(RuntimeError,'последовательность'):
            self.simulate(['sent','sent'],1)
        self.assertEqual(self.limit.save.call_count,1)
    def test_validation(self):
        for n in (0,21):
            self.assertRaises(ValueError,self.simulate,[],n)
