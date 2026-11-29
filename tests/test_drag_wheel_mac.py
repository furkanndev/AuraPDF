"""
AuraPDF - macOS sürükle-bırak tekerleği
=======================================
Quartz'dan okunan girdi durumu, imlecin altındaki pencere sahibi, oturum açılışında
başlatma (LaunchAgent) ve tek örnek kilidi.
"""

import os
import plistlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.i18n import LanguageManager  # noqa: E402
from src.core.platform import launch_agent  # noqa: E402
from src.core.platform.wheel_input_mac import (  # noqa: E402
    MASK_ALT, MASK_CMD, MASK_CTRL, MASK_SHIFT, owner_at, trigger_from_state,
)

DESKTOP = -2147483603

WINS = [
    # Dock'un tüm ekranı kaplayan görünmez penceresi ve Finder'ın sürükleme görüntüsü atlanmalı
    {"kCGWindowOwnerPID": 10, "kCGWindowOwnerName": "Dock", "kCGWindowLayer": 20,
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 3000, "Height": 2000}},
    {"kCGWindowOwnerPID": 50, "kCGWindowOwnerName": "Finder", "kCGWindowLayer": 500,
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 100, "Height": 100}},
    # AuraPDF'in kendi tekerlek penceresi atlanmalı
    {"kCGWindowOwnerPID": 999, "kCGWindowOwnerName": "AuraPDF", "kCGWindowLayer": 0,
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 200, "Height": 200}},
    {"kCGWindowOwnerPID": 77, "kCGWindowOwnerName": "Safari", "kCGWindowLayer": 0,
     "kCGWindowBounds": {"X": 1000, "Y": 0, "Width": 500, "Height": 500}},
    {"kCGWindowOwnerPID": 50, "kCGWindowOwnerName": "Finder", "kCGWindowLayer": 0,
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 800, "Height": 600}},
    {"kCGWindowOwnerPID": 50, "kCGWindowOwnerName": "Finder", "kCGWindowLayer": DESKTOP,
     "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 3000, "Height": 2000}},
]


def test_owner_skips_overlays_and_own_windows():
    assert owner_at(WINS, 10, 10, own_pid=999, desktop_layer=DESKTOP) == "Finder"


def test_owner_other_app_window():
    assert owner_at(WINS, 1100, 100, own_pid=999, desktop_layer=DESKTOP) == "Safari"


def test_owner_falls_through_to_desktop():
    assert owner_at(WINS, 2000, 1500, own_pid=999, desktop_layer=DESKTOP) == "Finder"


def test_owner_outside_all():
    assert owner_at(WINS, 5000, 5000, own_pid=999, desktop_layer=DESKTOP) == ""


@pytest.mark.parametrize("trigger,flags,middle,expected", [
    ("ctrl_alt", MASK_CMD | MASK_ALT, False, True),
    ("ctrl_alt", MASK_CTRL | MASK_ALT, False, False),  # Control, macOS'ta sağ tık demektir
    ("ctrl_alt", MASK_CMD, False, False),
    ("ctrl_shift", MASK_CMD | MASK_SHIFT, False, True),
    ("ctrl_shift", MASK_ALT | MASK_SHIFT, False, False),
    ("middle", 0, True, True),
    ("middle", MASK_CMD | MASK_ALT, False, False),
])
def test_trigger_mapping(trigger, flags, middle, expected):
    assert trigger_from_state(trigger, flags, middle) is expected


def test_agent_plist_contents():
    p = launch_agent.agent_plist(["/Applications/AuraPDF.app/Contents/MacOS/AuraPDF", "--tray"])
    assert p["Label"] == "com.aurapdf.pro.dragwheel"
    assert p["RunAtLoad"] is True
    assert p["ProgramArguments"] == ["/Applications/AuraPDF.app/Contents/MacOS/AuraPDF", "--tray"]
    assert p["ProcessType"] == "Interactive"


def test_set_enabled_writes_and_removes(tmp_path, monkeypatch):
    target = tmp_path / "LaunchAgents" / "com.aurapdf.pro.dragwheel.plist"
    monkeypatch.setattr(launch_agent, "agent_path", lambda: target)
    assert launch_agent.is_enabled() is False
    assert launch_agent.set_enabled(True, ["/x/AuraPDF", "--tray"]) is True
    assert launch_agent.is_enabled() is True
    with open(target, "rb") as f:
        assert plistlib.load(f)["ProgramArguments"] == ["/x/AuraPDF", "--tray"]
    assert launch_agent.set_enabled(False, []) is True
    assert not target.exists()
    assert launch_agent.set_enabled(False, []) is True  # zaten yoksa da başarılı


def test_mac_single_instance_lock(monkeypatch, tmp_path):
    from src.core import drag_wheel_service as svc
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("src.core.platform.app_support_dir", lambda: str(tmp_path))
    name = "Local" + chr(92) + "AuraPDF_Test_Lock_%d" % os.getpid()
    assert svc.helper_running(name) is False
    first = svc._acquire_single_instance_mutex(name)
    try:
        assert first is not None
        assert svc.helper_running(name) is True
        assert svc._acquire_single_instance_mutex(name) is None
    finally:
        first.unlock()
    assert svc.helper_running(name) is False


def test_mac_autostart_uses_launch_agent(monkeypatch):
    from src.core import drag_wheel_service as svc
    calls = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(launch_agent, "set_enabled", lambda on, cmd: calls.append((on, cmd)) or True)
    monkeypatch.setattr(launch_agent, "is_enabled", lambda: True)
    assert svc.set_autostart(True) is True
    assert calls and calls[0][0] is True and calls[0][1][-1] == "--tray"
    assert svc.is_autostart_enabled() is True


@pytest.mark.parametrize("key", [
    "settings_drag_wheel_desc", "tray_autostart", "wheel_cfg_trigger_hint", "tts_status_system_engine",
])
def test_windows_specific_strings_have_mac_variants(key):
    for lang in ("tr", "en"):
        text = LanguageManager.TRANSLATIONS[lang][f"{key}@mac"]
        for word in ("Windows", "Gezgin", "Explorer"):
            assert word not in text


def test_wheel_description_on_mac_mentions_finder_and_command_option(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    before = LanguageManager.get_language()
    try:
        LanguageManager.set_language("en")
        text = LanguageManager.tr("settings_drag_wheel_desc")
        assert "Finder" in text and "⌥⌘" in text
        assert LanguageManager.tr("wheel_cfg_trigger_ctrl_alt").startswith("⌥⌘")
    finally:
        LanguageManager.set_language(before)


# --------------------------------------------------------------------------- açılış yönlendirme
# Yardımcı ana uygulamayla aynı paket kimliğini taşır; macOS, Finder'dan açılan dosyaları ve
# uygulamayı yeniden açma isteğini çalışan yardımcıya gönderebilir. Yardımcı bunları ana
# uygulamaya iletmelidir.
from PyQt6.QtCore import QEvent, QUrl  # noqa: E402


class _FakeEvent:
    def __init__(self, kind, path=""):
        self._kind, self._path = kind, path

    def type(self):
        return self._kind

    def file(self):
        return self._path

    def url(self):
        return QUrl.fromLocalFile(self._path)


def _forwarder(_clock=None):
    from src.core.drag_wheel_service import MacLaunchForwarder
    calls = []
    fwd = MacLaunchForwarder(lambda action, paths: calls.append((action, paths)))
    return fwd, calls


def test_forwarder_sends_finder_pdf_to_main_app(tmp_path):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    t = [100.0]
    fwd, calls = _forwarder(lambda: t[0])
    assert fwd.eventFilter(None, _FakeEvent(QEvent.Type.FileOpen, str(pdf))) is True
    assert calls == [("open", [str(pdf)])]


def test_forwarder_ignores_non_pdf(tmp_path):
    txt = tmp_path / "a.txt"
    txt.write_text("x")
    fwd, calls = _forwarder(lambda: 100.0)
    assert fwd.eventFilter(None, _FakeEvent(QEvent.Type.FileOpen, str(txt))) is False
    assert calls == []


def test_forwarder_ignores_plain_activation():
    # Menü çubuğu simgesine tıklamak veya ana uygulama kapanınca etkinleşmek bir açılış isteği değildir
    t = [0.0]
    fwd, calls = _forwarder(lambda: t[0])
    t[0] = 1000.0  # açılıştan çok sonra
    assert fwd.eventFilter(None, _FakeEvent(QEvent.Type.ApplicationActivate)) is False
    assert calls == []


def test_forwarder_reopen_event_opens_main_app():
    # macOS'un "yeniden aç" Apple olayı (Dock / Applications / Spotlight ile açma)
    fwd, calls = _forwarder(lambda: 1000.0)
    fwd.reopen()
    assert calls == [("open", [])]


def test_reopen_handler_installs_without_error():
    pytest.importorskip("Foundation")
    from src.core.platform.wheel_input_mac import install_reopen_handler
    calls = []
    handler = install_reopen_handler(lambda: calls.append(1))
    assert handler is not None
    handler.handleReopen_withReplyEvent_(None, None)
    assert calls == [1]


def test_empty_open_payload_activates_main_window():
    from src.core.drag_wheel_service import build_payload
    assert build_payload("open", []) == "__ACTIVATE__"
    assert build_payload("open", ["/a.pdf"]) == "/a.pdf"


def test_stop_helper_terminates_lock_holder(monkeypatch, tmp_path):
    # Güncelleme kurulmadan önce eski yardımcı kapanmalı (eski kod çalışmaya devam etmesin)
    import subprocess
    import time
    from src.core import drag_wheel_service as svc
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("src.core.platform.app_support_dir", lambda: str(tmp_path))
    name = "Local" + chr(92) + "AuraPDF_StopTest_%d" % os.getpid()
    code = (
        "import sys, time; sys.path.insert(0, %r)\n"
        "import src.core.platform as p; p.app_support_dir = lambda: %r\n"
        "sys.platform = 'darwin'\n"
        "from src.core import drag_wheel_service as svc\n"
        "lock = svc._acquire_single_instance_mutex(%r); print('held', flush=True); time.sleep(30)\n"
    ) % (str(Path(__file__).resolve().parent.parent), str(tmp_path), name)
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "held"
        assert svc.helper_running(name) is True
        assert svc.stop_helper(name) is True
        proc.wait(timeout=5)
        time.sleep(0.2)
        assert svc.helper_running(name) is False
    finally:
        if proc.poll() is None:
            proc.kill()


def test_stop_helper_without_helper_is_noop(monkeypatch, tmp_path):
    from src.core import drag_wheel_service as svc
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("src.core.platform.app_support_dir", lambda: str(tmp_path))
    assert svc.stop_helper("Local" + chr(92) + "AuraPDF_None") is False


def test_dmg_install_stops_helper_first(monkeypatch, tmp_path):
    from src.core import updater
    from src.core import drag_wheel_service as svc
    dmg = tmp_path / "AuraPDF_2.4.dmg"
    dmg.write_bytes(b"x")
    order = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(svc, "stop_helper", lambda *a, **k: order.append("stop") or True)
    monkeypatch.setattr(updater.subprocess, "Popen", lambda cmd, *a, **k: order.append(cmd[0]))
    updater.launch_installer(str(dmg))
    assert order == ["stop", "open"]
