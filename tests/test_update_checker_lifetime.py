"""
AuraPDF - Güncelleme denetleyicisinin yaşam döngüsü
===================================================
Arka plan güncelleme denetimi sürerken sahibi (ana pencere veya ayarlar diyaloğu) kapanırsa
QThread çalışırken yok edilmemeli ("QThread: Destroyed while thread is still running" çökmesi).
"""

import gc
import time
import unittest

from PyQt6 import sip
from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QApplication

from src.core import updater


class UpdateCheckerLifetimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_checker_survives_owner_deletion(self):
        owner = QObject()
        checker = updater.UpdateChecker(parent=owner)
        checker.run = lambda: time.sleep(0.4)  # ağ isteği yerine yavaş iş
        checker.start()
        sip.delete(owner)
        del owner
        gc.collect()
        self.assertFalse(sip.isdeleted(checker), "sahibi silinince çalışan iş parçacığı yok edilmemeli")
        self.assertTrue(checker.wait(3000))
        for _ in range(5):
            self.app.processEvents()
        self.assertNotIn(checker, updater._ACTIVE_CHECKERS)



class QuitOrderTests(unittest.TestCase):
    def test_local_server_closed_before_waiting_for_checkers(self):
        # Kapanırken beklenen sürede çift tıklanan PDF, ölmekte olan örneğe gidip kaybolmamalı:
        # yerel sunucu beklemeden önce kapatılır, böylece yeni tıklama yeni bir örnek başlatır.
        import main
        order = []

        class FakeServer:
            def close(self):
                order.append("close")

        orig = updater.wait_for_active_checkers
        updater.wait_for_active_checkers = lambda *a, **k: order.append("wait")
        try:
            main.prepare_quit(FakeServer())
        finally:
            updater.wait_for_active_checkers = orig
        self.assertEqual(order, ["close", "wait"])
        main.prepare_quit(None)  # sunucu yoksa da çalışmalı


if __name__ == "__main__":
    unittest.main()
