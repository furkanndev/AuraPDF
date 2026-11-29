"""
AuraPDF - Platform temeli (macOS desteği)
=========================================
Günlük klasörü, platform bayrakları ve platformdan bağımsız dosya açma.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core import logger  # noqa: E402
from src.core import platform as aura_platform  # noqa: E402


def test_log_dir_on_mac_is_library_logs(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert logger.get_log_dir() == str(tmp_path / "Library" / "Logs" / "AuraPDF")


def test_log_dir_on_windows_unchanged(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert logger.get_log_dir() == os.path.join(str(tmp_path), "AuraPDF", "logs")


@pytest.mark.parametrize("plat,mac,win", [("darwin", True, False), ("win32", False, True), ("linux", False, False)])
def test_platform_flags_follow_sys_platform(monkeypatch, plat, mac, win):
    monkeypatch.setattr(sys, "platform", plat)
    assert aura_platform.is_mac() is mac
    assert aura_platform.is_windows() is win


def test_no_os_startfile_in_media_items():
    # Harici oynatıcıda açma macOS'ta da çalışmalı (os.startfile yalnızca Windows'ta vardır)
    assert "os.startfile" not in (ROOT / "src/document/media_items.py").read_text(encoding="utf-8")


def test_main_windows_only_calls_are_guarded():
    src = (ROOT / "main.py").read_text(encoding="utf-8")
    idx = src.index("SetCurrentProcessExplicitAppUserModelID")
    guard = src.rfind('if sys.platform == "win32":', 0, idx)
    assert guard != -1 and idx - guard < 200, "AppUserModelID/DPI çağrıları Windows koşuluna alınmalı"


def test_external_video_open_failure_is_reported(monkeypatch, tmp_path):
    # os.startfile hata fırlatırdı ve kullanıcı uyarı görürdü; QDesktopServices False döner — uyarı kaybolmamalı
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from src.document import media_items as mi
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    warnings = []
    monkeypatch.setattr(mi.QDesktopServices, "openUrl", staticmethod(lambda url: False))
    monkeypatch.setattr(mi.QMessageBox, "warning", staticmethod(lambda *a, **k: warnings.append(a)))

    class FakeDialog:
        video_url_or_path = str(video)

    mi.InternalVideoPlayerDialog._open_external(FakeDialog())
    assert len(warnings) == 1
