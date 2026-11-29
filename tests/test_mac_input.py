"""
AuraPDF - macOS girdi davranışları
==================================
Trackpad ile ⌘ + kaydırma her küçük olayda bir adım yakınlaştırıp sınıra fırlıyordu; tam ekran
kısayolu F11 macOS'ta "Masaüstünü Göster"dir; Finder'dan dosya gelince pencere zorla büyütülüyordu;
Mac klavyesindeki "delete" tuşu (Backspace) silme kısayollarını tetiklemiyordu.
"""

import sys
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.platform import keys  # noqa: E402
from src.core.zoom_input import WheelZoomAccumulator  # noqa: E402


def test_mac_fullscreen_and_redo_defaults(monkeypatch):
    base = {"fullscreen": "F11", "redo": "Ctrl+Y", "undo": "Ctrl+Z"}
    monkeypatch.setattr(sys, "platform", "darwin")
    mac = keys.platform_shortcut_defaults(base)
    assert mac["fullscreen"] == "Ctrl+Meta+F" and mac["redo"] == "Ctrl+Shift+Z" and mac["undo"] == "Ctrl+Z"
    assert base["fullscreen"] == "F11"  # kopya döner
    monkeypatch.setattr(sys, "platform", "win32")
    assert keys.platform_shortcut_defaults(base) == base


def test_meta_shown_as_control_symbol():
    assert keys.mac_shortcut_text("Ctrl+Meta+F") == "⌃⌘F"


@pytest.mark.parametrize("deltas,expected", [
    ([120], [1]),                    # fare tekerleği: her çentik bir adım (eski davranış)
    ([-120, -120], [-1, -1]),
    ([10] * 11, [0] * 11),           # trackpad: küçük olaylar birikir
    ([10] * 12, [0] * 11 + [1]),
    ([60, -60, 60], [0, 0, 0]),      # yön değişince birikim sıfırlanır
])
def test_wheel_zoom_accumulates(deltas, expected):
    acc = WheelZoomAccumulator()
    assert [acc.feed(d) for d in deltas] == expected


def test_momentum_events_are_ignored():
    acc = WheelZoomAccumulator()
    assert acc.feed(480, momentum=True) == 0


def test_pinch_accumulates():
    acc = WheelZoomAccumulator()
    assert acc.feed_pinch(0.03) == 0
    assert acc.feed_pinch(0.03) == 0
    assert acc.feed_pinch(0.03) == 1
    assert acc.feed_pinch(-0.1) == -1


def test_activate_window_does_not_force_maximize_on_mac(monkeypatch):
    import main
    calls = []

    class W:
        def windowState(self):
            return Qt.WindowState.WindowFullScreen

        def isMinimized(self):
            return False

        def setWindowState(self, s):
            calls.append(("state", s))

        def showMaximized(self):
            calls.append("max")

        def showNormal(self):
            calls.append("normal")

        def show(self):
            calls.append("show")

        def raise_(self):
            calls.append("raise")

        def activateWindow(self):
            calls.append("activate")

        def winId(self):
            return 0

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("src.core.platform.wheel_input_mac.activate_self", lambda: None)
    main.activate_window(W())
    assert "max" not in calls and ("state", Qt.WindowState.WindowFullScreen) not in calls[:0]
    assert "raise" in calls and "activate" in calls


def test_backspace_deletes_in_page_list_on_mac(monkeypatch):
    from PyQt6.QtGui import QShortcut
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    monkeypatch.setattr(sys, "platform", "darwin")
    from src.ui.dialogs import toolbox_dialogs as td
    from src.viewer import AuraPDFViewer
    viewer = AuraPDFViewer()
    dlg = td.PDFOrganizePagesDialog(viewer)
    try:
        seqs = {s.key().toString() for s in dlg.findChildren(QShortcut)}
        assert QKeySequence(Qt.Key.Key_Backspace).toString() in seqs
    finally:
        dlg.close()
        viewer.close()


def test_mac_wording_for_fullscreen_and_redo(monkeypatch):
    from src.core.i18n import LanguageManager
    monkeypatch.setattr(sys, "platform", "darwin")
    before = LanguageManager.get_language()
    try:
        LanguageManager.set_language("tr")
        assert LanguageManager.tr("redo") == "İleri Al (⇧⌘Z)"
        assert "⌃⌘F" in LanguageManager.tr("fullscreen_exit_hint") and "F11" not in LanguageManager.tr("fullscreen_exit_hint")
    finally:
        LanguageManager.set_language(before)
