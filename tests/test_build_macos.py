"""
AuraPDF - macOS paketleme yardımcıları
======================================
Info.plist değerleri, PyInstaller veri ayırıcısı ve platforma göre derleme seçimi.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import build_setup  # noqa: E402
from build_setup import mac_info_plist_overrides, parse_minos, pyinstaller_data_arg  # noqa: E402

OTOOL = """Load command 9
      cmd LC_BUILD_VERSION
  cmdsize 32
 platform 1
    minos 14.4
      sdk 26.0
"""


def test_plist_overrides():
    p = mac_info_plist_overrides("2.3.2", "14.4")
    assert p["CFBundleIdentifier"] == "com.aurapdf.pro"
    assert p["CFBundleName"] == "AuraPDF"
    assert p["CFBundleShortVersionString"] == "2.3.2"
    assert p["CFBundleVersion"] == "2.3.2"
    assert p["NSHighResolutionCapable"] is True
    assert p["LSMinimumSystemVersion"] == "14.4"
    doc = p["CFBundleDocumentTypes"][0]
    assert doc["LSItemContentTypes"] == ["com.adobe.pdf"]
    assert doc["CFBundleTypeRole"] == "Editor"
    assert doc["LSHandlerRank"] == "Alternate"


def test_parse_minos():
    assert parse_minos(OTOOL) == "14.4"
    assert parse_minos("no build version here") is None


def test_data_arg_uses_pathsep():
    assert pyinstaller_data_arg("a", "b") == f"a{os.pathsep}b"


def test_dmg_name_from_target_info(monkeypatch):
    monkeypatch.setattr(build_setup, "get_setup_target_info", lambda: ("Pro", "AuraPDF_Pro v2.3.2", "Pro v2.3.2"))
    assert build_setup.dmg_output_path().endswith(os.path.join("Kurulum", "Pro", "AuraPDF_Pro v2.3.2.dmg"))


def test_build_dispatches_by_platform(monkeypatch):
    calls = []
    monkeypatch.setattr(build_setup, "build_windows", lambda skip_pyinstaller=False: calls.append("win"))
    monkeypatch.setattr(build_setup, "build_macos", lambda skip_pyinstaller=False: calls.append("mac"))
    monkeypatch.setattr(sys, "platform", "win32")
    build_setup.build()
    monkeypatch.setattr(sys, "platform", "darwin")
    build_setup.build()
    assert calls == ["win", "mac"]
