from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, Mock
from tempfile import TemporaryDirectory
import app
import accounts
import queue

DATA = """[a]
username = @First_User
x-api-key = test-alpha
[b]
username = second_user
x-api-key = test%beta==
[c]
username =
x-api-key =
"""

class Selection(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name)/'telegram-keys.ini'
        self.path.write_text(DATA, encoding='utf-8-sig')
        p=patch.object(accounts,'FILE',self.path)
        p.start()
        self.addCleanup(p.stop)

    def test_select(self):
        self.assertEqual(accounts.resolve(' FIRST_USER '),'test-alpha')
        self.assertEqual(accounts.resolve('@SECOND_USER'),'test%beta==')

    def test_invalid(self):
        for alias in ('', '@', '@@First_User','http://t.me/first_user','unknown','first user'):
            with self.assertRaises(ValueError):
                accounts.resolve(alias)
        for bad in (DATA.replace('second_user','first_user'),DATA.replace('test%beta==','test-alpha'),
                    DATA.replace('test-alpha',''),DATA+'broken line with test-alpha', '[DEFAULT]\nx-api-key = test-alpha'):
            self.path.write_text(bad)
            with self.assertRaises(ValueError) as err:
                accounts.resolve('first_user')
            self.assertNotIn('test-alpha',str(err.exception))
        self.path.unlink()
        with self.assertRaises(ValueError):
            accounts.resolve('first_user')

    def test_launch(self):
        a=app.App.__new__(app.App)
        a.active=False
        a.shared=Mock()
        a.selected=lambda: {'id':123}
        a.limits=a.stop=None
        a.events=queue.Queue()
        a.account_status=Mock()
        a.begin=Mock()
        for attr,text in dict(count='3',clock='00:15',url='https://vk.ru/wall-1_2',
                              username='@Second_User',message='пример',deepface_var='off').items():
            widget=Mock()
            widget.get.return_value=text
            setattr(a,attr,widget)
        self.assertTrue(a.check_username())
        self.path.write_text(DATA.replace('test%beta==','new-sample'))
        a.toggle()
        args=a.begin.call_args.args[1]
        self.assertEqual(args[8],'new-sample')
        args[6]('example new-sample')
        self.assertNotIn('new-sample',a.events.get_nowait())
        a.username.get.return_value='unknown'
        with patch.object(app.messagebox,'showerror') as error:
            a.toggle()
            error.assert_called_once()
        a.begin.assert_called_once()
