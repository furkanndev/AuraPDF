"""
AuraPDF - Finder'dan dosya açma ve macOS uygulama menüsü
========================================================
macOS, Finder'da çift tıklanan veya "Birlikte Aç" ile açılan dosyaları komut satırı yerine
QFileOpenEvent ile gönderir. Olay pencere oluşmadan önce de gelebilir; kaybolmamalı.
"""

import sys
from pathlib import Path

import pytest
from PyQt6.QtCore import QEvent, QUrl
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.platform.file_open import FileOpenCollector  # noqa: E402
from src.ui.mac_menu import install_mac_app_menu  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


class QFileOpenEvent:
    """PyQt6'da QFileOpenEvent oluşturulamadığı için aynı arayüzü taşıyan sahte olay."""

    def __init__(self, path):
        self._path = path

    def type(self):
        return QEvent.Type.FileOpen

    def file(self):
        return self._path

    def url(self):
        return QUrl.fromLocalFile(self._path)


def _pdf(tmp_path, name="a.pdf"):
    p = tmp_path / name
    p.write_bytes(b"%PDF-1.4\n")
    return str(p)


def test_events_before_attach_are_queued(qapp, tmp_path):
    pdf = _pdf(tmp_path)
    c = FileOpenCollector()
    assert c.eventFilter(qapp, QFileOpenEvent(pdf)) is True
    opened = []
    c.attach(opened.append)
    assert opened == [pdf]


def test_events_after_attach_are_delivered(qapp, tmp_path):
    pdf = _pdf(tmp_path, "b.PDF")
    c = FileOpenCollector()
    opened = []
    c.attach(opened.append)
    c.eventFilter(qapp, QFileOpenEvent(pdf))
    assert opened == [pdf]


def test_non_pdf_is_ignored(qapp, tmp_path):
    txt = tmp_path / "x.txt"
    txt.write_text("x")
    c = FileOpenCollector()
    opened = []
    c.attach(opened.append)
    assert c.eventFilter(qapp, QFileOpenEvent(str(txt))) is False
    assert opened == []


def test_missing_file_is_ignored(qapp, tmp_path):
    c = FileOpenCollector()
    opened = []
    c.attach(opened.append)
    c.eventFilter(qapp, QFileOpenEvent(str(tmp_path / "yok.pdf")))
    assert opened == []


def test_mac_menu_none_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert install_mac_app_menu(object()) is None


def test_mac_menu_roles_and_settings_action(qapp, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    calls = []

    class FakeViewer(QWidget):
        def open_settings_dialog(self, initial_tab=None):
            calls.append("settings")

    viewer = FakeViewer()
    bar = install_mac_app_menu(viewer)
    actions = [a for m in bar.findChildren(type(bar.addMenu("x"))) for a in m.actions()]
    roles = {a.menuRole(): a for a in actions if isinstance(a, QAction)}
    assert QAction.MenuRole.PreferencesRole in roles
    assert QAction.MenuRole.QuitRole in roles
    roles[QAction.MenuRole.PreferencesRole].trigger()
    assert calls == ["settings"]


def test_qt_translator_loads_turkish(qapp):
    from PyQt6.QtCore import QCoreApplication
    from src.ui.mac_menu import install_qt_translator
    tr = install_qt_translator(qapp, "tr")
    try:
        assert tr is not None
        assert QCoreApplication.translate("MAC_APPLICATION_MENU", "Quit %1") != "Quit %1"
    finally:
        qapp.removeTranslator(tr)


def test_qt_translator_missing_language(qapp):
    from src.ui.mac_menu import install_qt_translator
    assert install_qt_translator(qapp, "xx") is None
