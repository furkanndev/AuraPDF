"""
AuraPDF - macOS kısayol gösterimi
=================================
Qt, macOS'ta `Ctrl` kısayollarını Command tuşuna eşler. Kayıtlı kısayollar ve çeviri
metinleri "Ctrl+Z" biçiminde kalır; macOS'ta ekranda gösterilirken ⌘ ⌥ ⇧ simgelerine çevrilir.

"Alt" ve "Shift" yalnızca bir kısayol zincirinin parçasıysa (bir "+" ile başka bir tuşa
bağlıysa) çevrilir; böylece Türkçe "Alt Bilgi", "Alt Sayfa" gibi metinler bozulmaz.
"""

import re
from functools import lru_cache

# Apple menülerindeki değiştirici sırası: Control, Option, Shift, Command
_APPLE_ORDER = ("Meta", "Alt", "Shift", "Ctrl")
MAC_SYMBOLS = {"Ctrl": "⌘", "Alt": "⌥", "Shift": "⇧", "Meta": "⌃"}

_MOD = r"(?:Ctrl|Shift|Alt|Meta)"
_CHAIN = re.compile(
    r"\b(?P<mods>" + _MOD + r"(?:\s*\+\s*" + _MOD + r"\b)*)\b"
    # Ayırıcı "+" ve ardından gelen tuş (tuş kalır, ayırıcı düşer) ...
    r"(?:(?P<sep>\s*\+\s*(?=[^\s)]))"
    # ... veya tek başına "-", "+", "=" tuşundan önceki boşluk ("Ctrl +", "Ctrl -")
    r"|(?P<gap>\s*(?=[-+=](?:[\s)\]]|$))))?"
)


def _replace(match: "re.Match") -> str:
    mods = [m.strip() for m in match.group("mods").split("+")]
    if "Ctrl" not in mods and len(mods) == 1 and match.group("sep") is None:
        # Tek başına "Alt"/"Shift" kelimesi ("Alt Bilgi", "Alt - Orta"): kısayol değil
        return match.group(0)
    return mac_modifier_symbols(mods)


@lru_cache(maxsize=4096)
def mac_shortcut_text(text: str) -> str:
    """Metindeki "Ctrl+Shift+S" gibi kısayol zincirlerini "⇧⌘S" biçimine çevirir."""
    if not text or not any(m in text for m in ("Ctrl", "Alt", "Shift")):
        return text
    return _CHAIN.sub(_replace, text)


def mac_modifier_symbols(modifiers) -> str:
    """["Ctrl", "Shift"] gibi değiştirici adlarını Apple sırasıyla (⌃⌥⇧⌘) simgelere çevirir."""
    names = [m.strip() for m in modifiers]
    ordered = sorted(names, key=lambda m: _APPLE_ORDER.index(m) if m in _APPLE_ORDER else len(_APPLE_ORDER))
    return "".join(MAC_SYMBOLS.get(m, m) for m in ordered)


def shortcut_label(text: str) -> str:
    """Kodda yazılı kısayol etiketini ("Ctrl+O", " (Ctrl+Shift+T)") platforma göre gösterir."""
    import sys
    return mac_shortcut_text(text) if sys.platform == "darwin" else text


# macOS'ta varsayılan kısayolların Mac karşılıkları (kullanıcının kaydettiği kısayollar korunur)
_MAC_DEFAULT_OVERRIDES = {
    "fullscreen": "Ctrl+Meta+F",   # ⌃⌘F; F11 macOS'ta "Masaüstünü Göster"dir
    "redo": "Ctrl+Shift+Z",        # ⇧⌘Z; Mac standardı
}


def platform_shortcut_defaults(defaults: dict) -> dict:
    """Varsayılan kısayol sözlüğünün platforma uygun kopyasını döner."""
    import sys
    result = dict(defaults)
    if sys.platform == "darwin":
        for key, value in _MAC_DEFAULT_OVERRIDES.items():
            if key in result:
                result[key] = value
    return result
