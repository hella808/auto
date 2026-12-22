import threading,queue,tempfile,time
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch,Mock
from team import Jobs,Shared,read_recipients
from checked_cache import CheckedCache
from screening import photo_decision
from live import verdict

class TeamTests(TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
    def test_status(self):
        for state in ('Помолвлена','Замужем за И.', 'Гражданский брак','В гражданском браке'):
            self.assertTrue(verdict(dict(family=state,matched_name=True)).startswith('Не подходит'))
        for state in ('Не замужем','в активном поиске','Не указано','Всё сложно',''):
            self.assertTrue(verdict(dict(family=state,matched_name=True)).startswith('Подходит'))
    def test_avatars(self):
        with patch('screening.estimate',return_value={'wedding':True,'faces':2}):
            self.assertEqual(photo_decision(['YQ=='],'chat','reason',True)[0],'skip')
        with patch('screening.estimate',return_value={'faces':1,'age':36}):
            self.assertEqual(photo_decision(['YQ=='],'photo','reason',True)[0],'chat')
    def test_shared_id(self):
        f=self.root/'ids.txt'
        f.write_text('1234\n@unknown')
        self.assertRaises(ValueError,read_recipients,f)
        f.write_text('1234\nhttps://vk.ru/user.test\n')
        c=Shared(read_recipients(f),CheckedCache(self.root/'c'))
        self.assertFalse(c.claim('1',['id900']))
        self.assertTrue(c.claim('1',['id1234']))
        self.assertFalse(c.claim('2',['https://vk.com/id1234']))
        c.remember('id1234','user.test')
        c.release('1')
        self.assertFalse(c.claim('2',['user.test']))
    def test_threads(self):
        worker=Jobs()
        rows=[dict(id=str(n),name='test',count=1,delay=0,url=f'https://vk.ru/wall-1_{n}') for n in range(1,6)]
        worker.stops={x['id']:threading.Event() for x in rows}
        worker.stops['4'].set()
        lock=threading.Lock()
        active=set()
        seen=[]
        def fake(url,pid,*args,**kwargs):
            with lock:
                active.add(pid)
                seen.append((len(active),pid,url))
            time.sleep(.045)
            with lock:active.remove(pid)
        with patch('live.run',side_effect=fake):
            worker.launch(rows,None,threading.Event(),None,('abc',True,'demo'),queue.Queue())
        self.assertEqual(max(n for n,_,_ in seen),2)
        self.assertEqual({i for _,i,_ in seen},{'1','2','3','5'})
        self.assertTrue(all(url.endswith('_'+i) for _,i,url in seen))
