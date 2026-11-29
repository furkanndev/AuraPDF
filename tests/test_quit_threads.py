"""
AuraPDF - Çıkışta çalışan iş parçacıkları
=========================================
AI analizi veya sayfa çizimi sürerken uygulamadan çıkılırsa, pencereyle birlikte yok edilen çalışan
QThread süreci çökertir ("QThread: Destroyed while thread is still running", SIGABRT). Çıkışta
çalışan iş parçacıkları durdurulup beklenmeli; süre içinde bitmeyenler çökmeye yol açmamalı.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r'''
import sys, time
sys.path.insert(0, {root!r})
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QApplication, QWidget
app = QApplication([])

class Polite(QThread):          # kesme isteğine uyar
    def run(self):
        while not self.isInterruptionRequested():
            time.sleep(0.02)

class Stubborn(QThread):        # kesmeyi dinlemez, süre dolduktan sonra da çalışır
    def run(self):
        time.sleep({stubborn})

win = QWidget()
dlg = QWidget(win)
a, b = Polite(dlg), Stubborn(win)
a.start(); b.start(); time.sleep(0.1)
import main
main.prepare_quit(None, thread_wait_ms=300)
del a, b
win.deleteLater(); app.processEvents()
del win, dlg
print("ok", flush=True)
'''


def _run(stubborn: float) -> subprocess.CompletedProcess:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    code = SCRIPT.format(root=str(ROOT), stubborn=stubborn)
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)


def test_running_threads_are_stopped_on_quit():
    res = _run(stubborn=0.2)
    assert res.returncode == 0, res.stderr[-800:]
    assert "ok" in res.stdout


def test_thread_outliving_wait_does_not_crash_on_exit():
    res = _run(stubborn=2.0)
    assert res.returncode == 0, res.stderr[-800:]
