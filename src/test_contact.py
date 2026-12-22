from unittest import TestCase
from unittest.mock import patch
from screening import screen,by_photo
from live import verdict

class Contact(TestCase):
    def test_priority(self):
        for fields,available,expected in [
            ({},True,'photo'),({},False,'skip'),({'age':'30'},True,'chat'),
            ({'age':'60'},True,'skip'),({'birth':'1990-04-04'},True,'chat'),
            ({'family':'замужем'},True,'skip'),({'age':'32'},False,'skip'),
            ({'error':'нет доступа'},True,'skip')]:
            self.assertEqual(screen(dict(matched_name=True,**fields),available,verdict)[0],expected)
    def test_estimates(self):
        for faces,age,expected in [(1,25,'chat'),(1,59,'chat'),(1,60,'skip'),(1,24,'skip'),(0,None,'skip'),(2,34,'skip'),(1,float('nan'),'skip')]:
            with patch('screening.estimate',return_value=dict(faces=faces,age=age)):
                self.assertEqual(by_photo('YQ==')[0],expected)
        self.assertEqual(by_photo(None)[0],'skip')
        self.assertEqual(by_photo('???')[0],'skip')
