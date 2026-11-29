"""
AuraPDF - Platform fontları
===========================
Windows'ta Segoe ailesi aynen kalır; macOS'ta sistemde gerçekten bulunan aileler kullanılır.
"""

import sys
from pathlib import Path

import pytest
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.platform import fonts  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_windows_families_unchanged(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert (fonts.ui_font_family(), fonts.script_font_family(), fonts.emoji_font_family()) == \
           ("Segoe UI", "Segoe Script", "Segoe UI Emoji")
    assert fonts.ui_font_label() == "Segoe UI (Modern Windows)"


def test_mac_families(qapp, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    fam = fonts.ui_font_family()
    assert fam and "Segoe" not in fam
    assert fonts.script_font_family() == "Snell Roundhand"
    assert fonts.emoji_font_family() == "Apple Color Emoji"
    assert "Segoe" not in fonts.ui_font_label()


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS'ta kurulu fontlar")
def test_mac_families_are_installed(qapp):
    families = set(QFontDatabase.families())
    assert fonts.script_font_family() in families
    assert fonts.emoji_font_family() in families


def test_content_font_is_public_family(qapp, monkeypatch):
    # Font seçim listelerinde ve PDF içeriğinde gizli sistem adı (".AppleSystemUIFont") görünmemeli
    monkeypatch.setattr(sys, "platform", "darwin")
    assert fonts.content_font_family() == "Helvetica Neue"
    assert not fonts.ui_font_label().startswith(".")
    monkeypatch.setattr(sys, "platform", "win32")
    assert fonts.content_font_family() == "Segoe UI"


def test_pickers_use_content_font():
    root = Path(__file__).resolve().parent.parent / "src"
    for rel in ("ui/popups.py", "ui/dialogs/media_dialogs.py", "ui/dialogs/toolbox_dialogs.py", "ui/direct_text_editor.py"):
        text = (root / rel).read_text(encoding="utf-8")
        assert '"Courier New", ui_font_family()' not in text, rel
        assert '"segoe": ui_font_family()' not in text, rel
        assert "return ui_font_family()" not in text, rel
