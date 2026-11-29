"""
AuraPDF - Dosyayı varsayılan uygulamada açma ve dosya yöneticisinde gösterme
============================================================================
os.startfile ve "explorer /select" yalnızca Windows'ta vardır; macOS'ta ek açma, Word/PowerPoint/
Excel çıktısını açma ve "Dosya Konumunu Aç" sessizce çalışmıyordu.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.platform import shell  # noqa: E402
from src.core.i18n import LanguageManager  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_open_path_uses_desktop_services(monkeypatch, tmp_path):
    f = tmp_path / "a b.docx"
    f.write_text("x")
    urls = []
    monkeypatch.setattr(shell.QDesktopServices, "openUrl", staticmethod(lambda u: urls.append(u) or True))
    assert shell.open_path(str(f)) is True
    assert urls[0].toLocalFile() == str(f)


def test_open_path_missing_file_returns_false(tmp_path):
    assert shell.open_path(str(tmp_path / "yok.pdf")) is False


def test_reveal_on_mac_uses_open_r(monkeypatch, tmp_path):
    f = tmp_path / "a.pdf"
    f.write_text("x")
    calls = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(shell.subprocess, "Popen", lambda cmd, *a, **k: calls.append(cmd))
    assert shell.reveal_in_file_manager(str(f)) is True
    assert calls == [["open", "-R", str(f)]]


def test_reveal_on_windows_unchanged(monkeypatch, tmp_path):
    f = tmp_path / "a.pdf"
    f.write_text("x")
    calls = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shell.subprocess, "Popen", lambda cmd, *a, **k: calls.append(cmd))
    shell.reveal_in_file_manager(str(f))
    assert calls == [f'explorer /select,"{f}"']


def test_no_windows_only_shell_calls_in_src():
    offenders = []
    for p in (ROOT / "src").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            if "os.startfile(" in line and p.name not in ("updater.py", "shell.py"):
                offenders.append(f"{p.name}:{i}")
            if re.search(r"explorer\s*/select", line) and p.name != "shell.py":
                offenders.append(f"{p.name}:{i}")
    assert offenders == []


def test_show_in_finder_wording_on_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    for lang in ("tr", "en"):
        assert "Finder" in LanguageManager.TRANSLATIONS[lang]["sidebar_open_containing_folder@mac"]


def test_calibre_found_in_mac_app_bundle(monkeypatch):
    from src.ui.dialogs import toolbox_dialogs as td
    target = "/Applications/calibre.app/Contents/MacOS/ebook-convert"
    monkeypatch.setattr(td.shutil, "which", lambda name: None)
    monkeypatch.setattr(td.os.path, "isfile", lambda p: p == target)
    assert td.get_ebook_convert_path() == target
