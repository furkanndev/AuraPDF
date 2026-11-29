"""
AuraPDF - macOS font dosyaları
==============================
PDF'e metin yazarken (metin kutuları, tablolar, sayfa numarası, filigran, doğrudan düzenleme)
Türkçe ve diğer Unicode karakterleri taşıyan gerçek bir TrueType dosyası gerekir. Windows'ta
`%WINDIR%\\Fonts` kullanılır (direct_text_editor.get_unicode_font_path); bu modül macOS karşılığıdır.

macOS'ta bulunmayan Windows fontları (Calibri, Segoe UI, Consolas, Aptos...) önce kullanıcının
kurduğu kopyada aranır, yoksa en yakın macOS fontuna, en son da Arial / Arial Unicode'a düşülür.
"""

import os
from typing import List, Optional, Tuple

# Arama sırası: kullanıcının kurduğu fontlar, sistem geneli, Apple'ın ek fontları
FONT_DIRS = (
    os.path.expanduser("~/Library/Fonts"),
    "/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
    "/System/Library/Fonts",
)

# aile anahtarı -> (normal, kalın, italik, kalın italik) macOS dosya adları
_MAC_FILES = {
    "arial": ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf", "Arial Bold Italic.ttf"),
    "times": ("Times New Roman.ttf", "Times New Roman Bold.ttf",
              "Times New Roman Italic.ttf", "Times New Roman Bold Italic.ttf"),
    "verdana": ("Verdana.ttf", "Verdana Bold.ttf", "Verdana Italic.ttf", "Verdana Bold Italic.ttf"),
    "georgia": ("Georgia.ttf", "Georgia Bold.ttf", "Georgia Italic.ttf", "Georgia Bold Italic.ttf"),
    "tahoma": ("Tahoma.ttf", "Tahoma Bold.ttf", "Tahoma.ttf", "Tahoma Bold.ttf"),
    "trebuchet": ("Trebuchet MS.ttf", "Trebuchet MS Bold.ttf",
                  "Trebuchet MS Italic.ttf", "Trebuchet MS Bold Italic.ttf"),
    "courier": ("Courier New.ttf", "Courier New Bold.ttf",
                "Courier New Italic.ttf", "Courier New Bold Italic.ttf"),
    "impact": ("Impact.ttf",) * 4,
}

# macOS'ta bulunmayan Windows fontları: kullanıcı kurduysa Windows dosya adıyla, yoksa yakın aile
_WINDOWS_ONLY = {
    "calibri": (("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"), "arial"),
    "segoe": (("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf"), "arial"),
    "aptos": (("aptos.ttf", "aptos-bold.ttf", "aptos-italic.ttf", "aptos-bolditalic.ttf"), "arial"),
    "consolas": (("consola.ttf", "consolab.ttf", "consolai.ttf", "consolaz.ttf"), "courier"),
    "gothic": (("gothic.ttf", "gothicb.ttf", "gothici.ttf", "gothicbi.ttf"), "arial"),
    "century": (("century.ttf",) * 4, "georgia"),
}

_UNICODE_FALLBACK = "Arial Unicode.ttf"


def _style_index(bold: bool, italic: bool) -> int:
    return 3 if (bold and italic) else 1 if bold else 2 if italic else 0


def _find(names: Tuple[str, ...], dirs=FONT_DIRS) -> Optional[str]:
    for name in names:
        for d in dirs:
            path = os.path.join(d, name)
            if os.path.isfile(path):
                return path
    return None


def _family_key(fn_low: str, keys) -> Optional[str]:
    for key in keys:
        if key in fn_low or fn_low.startswith(key) or (fn_low and key.startswith(fn_low)):
            return key
    return None


def mac_font_path(fn_low: str, bold: bool = False, italic: bool = False) -> str:
    """Normalleştirilmiş aile adı (küçük harf, boşluksuz) için macOS font dosyası; yoksa ''."""
    idx = _style_index(bold, italic)
    candidates: List[str] = []

    key = _family_key(fn_low, _MAC_FILES)
    if key:
        files = _MAC_FILES[key]
        candidates += [files[idx], files[0]]
    else:
        win_key = _family_key(fn_low, _WINDOWS_ONLY)
        if win_key:
            win_files, near = _WINDOWS_ONLY[win_key]
            candidates += [win_files[idx], win_files[0]]
            candidates += [_MAC_FILES[near][idx], _MAC_FILES[near][0]]

    arial = _MAC_FILES["arial"]
    candidates += [arial[idx], arial[0], _UNICODE_FALLBACK]
    return _find(tuple(candidates)) or ""
