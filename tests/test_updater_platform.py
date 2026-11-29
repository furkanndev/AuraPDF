"""
AuraPDF - Güncelleyicinin platforma göre kurulum dosyası seçmesi
================================================================
Aynı GitHub sürümünde Windows (.exe) ve macOS (.dmg) dosyaları yan yana yayımlanır;
her platform yalnızca kendi dosyasını indirir.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core import updater  # noqa: E402
from src.core.updater import default_installer_name, select_release_asset  # noqa: E402

ASSETS = [
    {"name": "AuraPDF_Pro v2.4.dmg", "browser_download_url": "https://github.com/x/y/releases/download/a.dmg"},
    {"name": "AuraPDF_Pro v2.4.exe", "browser_download_url": "https://github.com/x/y/releases/download/a.exe"},
]


def test_select_exe_on_windows():
    assert select_release_asset(ASSETS, "win32")["name"].endswith(".exe")


def test_select_dmg_on_mac():
    assert select_release_asset(ASSETS, "darwin")["name"].endswith(".dmg")


def test_extension_match_is_case_insensitive():
    assert select_release_asset([{"name": "AuraPDF.DMG"}], "darwin")["name"] == "AuraPDF.DMG"


def test_no_matching_asset():
    assert select_release_asset([{"name": "x.exe"}], "darwin") is None
    assert select_release_asset(ASSETS, "linux") is None
    assert select_release_asset([], "win32") is None


def test_default_names():
    assert default_installer_name("2.4", "darwin") == "AuraPDF_2.4.dmg"
    assert default_installer_name("2.4", "win32") == "AuraPDF_2.4_Setup.exe"


def test_launch_dmg_uses_open(monkeypatch, tmp_path):
    dmg = tmp_path / "AuraPDF_2.4.dmg"
    dmg.write_bytes(b"x")
    calls = []
    monkeypatch.setattr(sys, "platform", "darwin")
    # Testte bilgisayardaki gerçek çark yardımcısı kapatılmasın
    monkeypatch.setattr("src.core.drag_wheel_service.stop_helper", lambda *a, **k: False)
    monkeypatch.setattr(updater.subprocess, "Popen", lambda cmd, *a, **k: calls.append(cmd))
    assert updater.launch_installer(str(dmg)) is True
    assert calls == [["open", str(dmg)]]
