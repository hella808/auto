from unittest import TestCase
from live import post_url,verdict

class Live(TestCase):
    def test_links(self):
        for url in ('m.vk.com/wall-1_2?reply=45','https://vk.ru/group?w=wall-1_2'):
            self.assertEqual(post_url(url),'https://vk.ru/wall-1_2' if 'vk.ru' in url else 'https://vk.com/wall-1_2')
        post='https://vk.ru/wall-229335925_918'
        self.assertEqual(post_url(post+'?w=reactions-229335925_918'),post)
        for url in ('https://vk.com.evil/wall-2_3','file:///wall-1_2','https://vk.com/id1'):
            self.assertRaises(ValueError,post_url,url)
    def test_visible(self):
        p=dict(age='34',city='Москва',country='Россия',sex='Женский',job='Историк')
        self.assertTrue(verdict(p).startswith('Подходит'))
        self.assertTrue(verdict(dict(p,age=67)).startswith('Не подходит'))
        self.assertTrue(verdict(dict(p,job='пенсионер')).startswith('Не подходит'))
        self.assertTrue(verdict(dict(p,sex=None)).startswith('Проверить вручную'))
        self.assertTrue(verdict({}).startswith('Проверить вручную'))
        self.assertTrue(verdict(dict(p,city=None,age=20)).startswith('Не подходит'))
    def test_optional_vk_fields(self):
        for fields in ({},{'age':25},{'age':59},{'age':None,'city':'—','family':'не указано'},{'family':'не замужем','city':'Москва'}):
            self.assertTrue(verdict(dict(matched_name=True,**fields)).startswith('Подходит'),fields)
        for fields in ({'age':24},{'age':60},{'family':'замужем'},{'city':'г. Донецк'},{'sex':'Мужской'},{'job':'пенсионер'},{'country':'Италия'}):
            self.assertTrue(verdict(dict(matched_name=True,**fields)).startswith('Не подходит'),fields)
        self.assertTrue(verdict(dict(matched_name=True,error='Закрыто')).startswith('Проверить вручную'))
