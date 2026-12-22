import unittest
from filters import evaluate

class FilterTests(unittest.TestCase):
    def result(self,photo=None,**change):
        p=dict(sex="Женский",age=38,country="Россия",city="Казань",family="Не замужем")
        p.update(change)
        return evaluate(p,photo)[0]
    def test_age(self):
        for age in (25,59):self.assertEqual(self.result(age=age),"Подходит")
        for age in (24,60):self.assertEqual(self.result(age=age),"Не подходит")
    def test_fields(self):
        # пол / замужем / город из стоп-листа / стоп-работа — отказ
        for change in (dict(sex="Мужской"),dict(sex=""),dict(family="Замужем"),dict(city="Донецк"),dict(job="Временно не работаю")):
            self.assertEqual(self.result(**change),"Не подходит")
        # пустая страна допускается; семейные статусы «не замужем / поиск / сложно / пусто» — в работу
        self.assertEqual(self.result(country=""),"Подходит")
        for family in ("Не замужем","В активном поиске","Всё сложно","","Не указано"):
            self.assertEqual(self.result(family=family),"Подходит")
        for family in ("Замужем","Помолвлена","Гражданский брак","В гражданском браке","Обручена"):
            self.assertEqual(self.result(family=family),"Не подходит")
    def test_no_face(self):
        self.assertEqual(self.result(dict(faces=0)),"Подходит")
    def test_review(self):
        for photo in (dict(faces=1,age=62),dict(faces=2),dict(error="Ошибка")):
            self.assertEqual(self.result(photo),"Проверить вручную")
        self.assertEqual(self.result(dict(faces=1,age=36),age=18),"Не подходит")
        # возраст из фото в диапазоне 25–59 → подходит
        self.assertEqual(self.result(dict(faces=1,age=36),age=""),"Подходит")
    def test_close(self):
        self.assertEqual(self.result(dict(faces=1,age=40)),"Подходит")
