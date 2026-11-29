"""
AuraPDF - Platform fontları
===========================
Arayüz, el yazısı ve emoji için platformda gerçekten bulunan font ailelerini döner.

Windows'ta Segoe ailesi (değişmez); macOS'ta sistem arayüz fontu (SF Pro),
Snell Roundhand ve Apple Color Emoji. Uygulama kodunda sabit "Segoe ..." adı
yazılmaz; her zaman bu modül kullanılır (bkz. tests/test_static_guards.py).
"""

import sys

_WIN_UI = "Segoe UI"
_WIN_SCRIPT = "Segoe Script"
_WIN_EMOJI = "Segoe UI Emoji"

_MAC_SCRIPT = "Snell Roundhand"
_MAC_EMOJI = "Apple Color Emoji"
_MAC_UI_FALLBACK = "Helvetica Neue"

_mac_ui_cache = None


def _mac_ui_family() -> str:
    global _mac_ui_cache
    if _mac_ui_cache is None:
        family = ""
        try:
            from PyQt6.QtGui import QFontDatabase
            from PyQt6.QtWidgets import QApplication
            if QApplication.instance() is not None:
                family = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
        except Exception:
            family = ""
        if not family:
            return _MAC_UI_FALLBACK  # QApplication yokken önbelleğe alma; sonra gerçek aile alınır
        _mac_ui_cache = family
    return _mac_ui_cache


def ui_font_family() -> str:
    """Arayüz metinleri için font ailesi."""
    if sys.platform == "darwin":
        return _mac_ui_family()
    return _WIN_UI


def script_font_family() -> str:
    """İmza ve el yazısı görünümü için varsayılan font ailesi."""
    return _MAC_SCRIPT if sys.platform == "darwin" else _WIN_SCRIPT


def emoji_font_family() -> str:
    """Renkli emoji çizimi için font ailesi."""
    return _MAC_EMOJI if sys.platform == "darwin" else _WIN_EMOJI


def content_font_family() -> str:
    """Belge içeriği ve font seçim listeleri için modern sans-serif aile.

    macOS'un arayüz fontu gizli bir addır (".AppleSystemUIFont"); kullanıcıya gösterilmez ve PDF'e
    yazılmaz. Onun yerine her Mac'te bulunan Helvetica Neue kullanılır. Windows'ta Segoe UI."""
    return _MAC_UI_FALLBACK if sys.platform == "darwin" else _WIN_UI


def ui_font_label() -> str:
    """Font seçim listelerinde modern sans-serif seçeneğinin etiketi."""
    if sys.platform == "darwin":
        return f"{content_font_family()} (macOS)"
    return f"{_WIN_UI} (Modern Windows)"
