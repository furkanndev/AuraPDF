"""
AuraPDF - macOS mikrofon izni
=============================
macOS, Info.plist'te kullanım açıklaması olmadan mikrofona erişen uygulamayı sonlandırır; izin
verilmemişse kayıt sessizce boş kalır. Kayıt, izin sonucu bilindikten sonra başlamalıdır.
"""

import sys
from pathlib import Path

from PyQt6.QtCore import Qt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.platform import permissions  # noqa: E402

G, D, U = Qt.PermissionStatus.Granted, Qt.PermissionStatus.Denied, Qt.PermissionStatus.Undetermined


class FakeApp:
    def __init__(self, status, answer=None):
        self.status, self.answer, self.requested = status, answer, False

    def checkPermission(self, perm):  # noqa: N802
        return self.status

    def requestPermission(self, perm, callback):  # noqa: N802
        self.requested = True

        class P:
            pass

        self.status = self.answer
        callback(perm)


def _run(monkeypatch, platform, app):
    monkeypatch.setattr(sys, "platform", platform)
    got = []
    permissions.request_microphone(got.append, app=app)
    return got


def test_windows_never_asks(monkeypatch):
    app = FakeApp(D)
    assert _run(monkeypatch, "win32", app) == [True]
    assert app.requested is False


def test_mac_already_granted(monkeypatch):
    assert _run(monkeypatch, "darwin", FakeApp(G)) == [True]


def test_mac_denied_does_not_ask_again(monkeypatch):
    app = FakeApp(D)
    assert _run(monkeypatch, "darwin", app) == [False]
    assert app.requested is False


def test_mac_undetermined_asks_and_reports_answer(monkeypatch):
    app = FakeApp(U, answer=G)
    assert _run(monkeypatch, "darwin", app) == [True]
    assert app.requested is True
    app = FakeApp(U, answer=D)
    assert _run(monkeypatch, "darwin", app) == [False]


def test_microphone_usage_description_in_plist():
    import build_setup
    p = build_setup.mac_info_plist_overrides("2.3.2", "14.4")
    assert p.get("NSMicrophoneUsageDescription")


def test_record_dialog_waits_for_permission(monkeypatch):
    from PyQt6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from src.ui.dialogs import media_dialogs as md
    shown = []
    monkeypatch.setattr(md, "request_microphone", lambda cb: cb(False))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: shown.append(self.text()) or 0)
    dlg = md.AudioRecordDialog()
    recorded = []
    monkeypatch.setattr(dlg.recorder, "record", lambda: recorded.append(1))
    dlg._start_record()
    assert recorded == [] and dlg.is_recording is False
    assert shown and dlg.btn_start.isEnabled()
    class FakeSource:  # gerçek mikrofona dokunma (macOS izin penceresinde bekler)
        def __init__(self, *a, **k):
            pass

        def start(self):
            return None

        def stop(self):
            pass

    monkeypatch.setattr(md, "QAudioSource", FakeSource)
    monkeypatch.setattr(dlg.level_timer, "start", lambda *a: None)
    monkeypatch.setattr(md, "request_microphone", lambda cb: cb(True))
    dlg._start_record()
    assert recorded == [1] and dlg.is_recording is True
    dlg.recorder.stop = lambda: None
    dlg.close()
