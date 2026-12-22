import threading
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import dolphin, simulation, directory, core, ui

class Lite(unittest.TestCase):
    def test_search(self):
        self.assertTrue(directory.matches(dict(id="1",name="#BLE01 2"),"#ble"))
        self.assertFalse(directory.matches(dict(id="2",name="#bleu"),"#ble"))
    def test_clock(self):
        self.assertEqual(ui.clock_seconds("01:15"),75)
        self.assertRaises(ValueError,ui.clock_seconds,"01:60")
    def test_local(self):
        with TemporaryDirectory() as t, patch("socket.socket.connect",side_effect=AssertionError):
            l=core.Limits(Path(t)/"test.json")
            stop=threading.Event()
            simulation.run("5",2,0,l,stop,print,lambda n:None)
            self.assertEqual(len(l.recent("5")),2)
            stop.set()
            self.assertRaises(core.Cancelled,simulation.run,"5",1,1,l,stop,print,print)
            self.assertEqual(len(l.recent("5")),2)
    def test_probe(self):
        with patch("dolphin.active_endpoint",return_value="test"),patch("dolphin.local_json") as launch,patch("dolphin.check_cdp") as check:
            dolphin.probe("1",False,threading.Event(),print)
            launch.assert_not_called()
            check.assert_called_once_with("test")
    def test_launch(self):
        with patch("dolphin.active_endpoint",return_value=None),patch("dolphin.local_json",return_value={"automation":{"port":9222}}),patch("dolphin.check_cdp") as check:
            dolphin.probe("1",True,threading.Event(),print)
            check.assert_called_once_with("http://127.0.0.1:9222")
