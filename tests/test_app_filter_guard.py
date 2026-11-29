"""
AuraPDF - Bellek temizliği sırasında uygulama olay filtresi koruması
====================================================================
Python'un döngüsel bellek temizliği sahipsiz bir pencere ağacını yok ederken Qt, alt pencereler için
olay gönderir. Uygulama genelindeki Python olay filtreleri yarı silinmiş nesneyi çevirmeye çalışınca
süreç çöker (SIGSEGV). Koruma, temizlik süresince filtreleri çıkarıp sonra aynı sırayla geri takar.
"""

import sys
import threading
from pathlib import Path

import pytest
from PyQt6.QtCore import QCoreApplication, QEvent, QObject
from PyQt6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core import app_filter_guard as guard  # noqa: E402


class Counter(QObject):
    def __init__(self, name, log):
        super().__init__()
        self.name, self.log = name, log

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.Type.User:
            self.log.append(self.name)
        return False


@pytest.fixture
def app():
    a = QApplication.instance() or QApplication([])
    guard.install(a)
    return a


def _send(app):
    target = QObject()
    QCoreApplication.sendEvent(target, QEvent(QEvent.Type.User))


def test_filters_detached_during_gc_and_restored_in_order(app):
    log = []
    first, second = Counter("first", log), Counter("second", log)
    app.installEventFilter(first)
    app.installEventFilter(second)
    try:
        _send(app)
        assert log == ["second", "first"]  # Qt: en son kurulan önce çağrılır
        log.clear()
        guard._on_gc("start", {})
        _send(app)
        assert log == []  # temizlik sırasında hiçbir Python filtresi çağrılmaz
        guard._on_gc("stop", {})
        _send(app)
        assert log == ["second", "first"]  # aynı sırayla geri takıldı
    finally:
        app.removeEventFilter(first)
        app.removeEventFilter(second)


def test_removed_filter_is_not_reinstalled(app):
    log = []
    f = Counter("f", log)
    app.installEventFilter(f)
    app.removeEventFilter(f)
    guard._on_gc("start", {})
    guard._on_gc("stop", {})
    _send(app)
    assert log == []


def test_gc_in_worker_thread_does_not_touch_filters(app):
    log = []
    f = Counter("f", log)
    app.installEventFilter(f)
    try:
        t = threading.Thread(target=lambda: guard._on_gc("start", {}))
        t.start()
        t.join()
        _send(app)
        assert log == ["f"]  # çalışan iş parçacığındaki temizlik GUI filtrelerine dokunmaz
    finally:
        app.removeEventFilter(f)


def test_install_is_idempotent(app):
    import gc
    guard.install(app)
    guard.install(app)
    assert gc.callbacks.count(guard._on_gc) == 1
