"""
AuraPDF - macOS kısayol gösterimi
=================================
macOS'ta Ctrl kısayolları Qt tarafından Cmd'ye eşlenir; ekranda da ⌘ ⌥ ⇧ simgeleri görünmeli.
Türkçe "Alt" kelimesi (Alt Bilgi, Alt Sayfa) kısayol sanılmamalı.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.i18n import LanguageManager  # noqa: E402
from src.core.platform import keys  # noqa: E402
from src.core.shortcut_helper import format_shortcut_display  # noqa: E402


@pytest.fixture(autouse=True)
def _restore_language():
    before = LanguageManager.get_language()
    yield
    LanguageManager.set_language(before)


@pytest.mark.parametrize("src,expected", [
    ("Geri Al (Ctrl+Z)", "Geri Al (⌘Z)"),
    ("Genişliğe Sığdır (Ctrl+0)", "Genişliğe Sığdır (⌘0)"),
    ("Yakınlaştır (Ctrl +)", "Yakınlaştır (⌘+)"),
    ("Uzaklaştır (Ctrl -)", "Uzaklaştır (⌘-)"),
    ("Farklı Kaydet (Ctrl+Shift+S)", "Farklı Kaydet (⇧⌘S)"),
    ("Ctrl + Alt (önerilen)", "⌥⌘ (önerilen)"),
    ("Shift+Enter ile yeni satır", "⇧Enter ile yeni satır"),
    ("Alt Bilgi", "Alt Bilgi"),
    ("Shift tuşuyla seçin", "Shift tuşuyla seçin"),
    ("Alt Sayfa Ekle", "Alt Sayfa Ekle"),
    ("Altyazı", "Altyazı"),
    ("Ctrl+Alt+Shift+K", "⌥⇧⌘K"),
    ("Alt - Orta (Standart)", "Alt - Orta (Standart)"),
    ("Alt - Sol", "Alt - Sol"),
    ("Önceki Görünüme Dön (Alt + Sol Ok)", "Önceki Görünüme Dön (⌥Sol Ok)"),
    ("Font Büyüt (Ctrl+])", "Font Büyüt (⌘])"),
    ("Alt+Left", "⌥Left"),
])
def test_mac_shortcut_text(src, expected):
    assert keys.mac_shortcut_text(src) == expected


def test_tr_prefers_mac_variant(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_demo", "Ctrl+Alt")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_demo@mac", "Control + Option")
    LanguageManager.set_language("tr")
    assert LanguageManager.tr("x_demo") == "Control + Option"


def test_tr_converts_shortcuts_on_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    LanguageManager.set_language("tr")
    assert LanguageManager.tr("undo") == "Geri Al (⌘Z)"


def test_tr_formats_after_conversion(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_fmt", "{n} sayfa (Ctrl+P)")
    LanguageManager.set_language("tr")
    assert LanguageManager.tr("x_fmt", n=3) == "3 sayfa (⌘P)"


def test_tr_unchanged_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_demo@mac", "Control + Option")
    monkeypatch.setitem(LanguageManager.TRANSLATIONS["tr"], "x_demo", "Ctrl+Alt")
    LanguageManager.set_language("tr")
    assert LanguageManager.tr("undo") == "Geri Al (Ctrl+Z)"
    assert LanguageManager.tr("x_demo") == "Ctrl+Alt"


def test_mouse_shortcut_display_on_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    text = format_shortcut_display("Ctrl+Mouse:Middle")
    assert "⌘" in text and "Ctrl" not in text


def test_mouse_shortcut_display_on_windows_unchanged(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert "Ctrl + " in format_shortcut_display("Ctrl+Mouse:Middle")


def test_keyboard_shortcut_display_on_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert format_shortcut_display("Ctrl+Shift+S") == "⇧⌘S"


def test_mouse_presets_use_symbols_on_mac(monkeypatch):
    from src.core.shortcut_helper import get_mouse_preset_options
    monkeypatch.setattr(sys, "platform", "darwin")
    labels = dict(get_mouse_preset_options())
    assert labels["Ctrl+Mouse:Middle"].startswith("⌘ + ")
    assert labels["Alt+Mouse:Middle"].startswith("⌥ + ")
    assert labels["Mouse:Middle"] == LanguageManager.tr("shortcut_mouse_middle")


def test_shortcut_label_platforms(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert keys.shortcut_label(" (Ctrl+Shift+T)") == " (⇧⌘T)"
    assert keys.shortcut_label("Ctrl + F") == "⌘F"
    monkeypatch.setattr(sys, "platform", "win32")
    assert keys.shortcut_label(" (Ctrl+Shift+T)") == " (Ctrl+Shift+T)"


def test_no_raw_ctrl_labels_in_ui_code():
    # Ekranda gösterilen kısayol etiketleri shortcut_label/tr üzerinden geçmeli (macOS'ta ⌘)
    import re
    root = Path(__file__).resolve().parent.parent / "src"
    offenders = []
    pattern = re.compile(r"""(setToolTip|addAction|QLabel|setText|QTableWidgetItem)\(.*Ctrl\s*\+""")
    for p in root.rglob("*.py"):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line) and "shortcut_label(" not in line:
                offenders.append(f"{p.name}:{i}")
    assert offenders == []
