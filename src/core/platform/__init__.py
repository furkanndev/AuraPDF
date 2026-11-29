"""
AuraPDF - Platform katmanı
==========================
Windows ve macOS arasında farklılaşan davranışların ortak giriş noktası.

Platform, çağrı anında `sys.platform` üzerinden okunur (modül yüklenirken sabitlenmez);
böylece testler `sys.platform`'u yamalayarak her iki kod yolunu da doğrulayabilir.
"""

import sys


def is_mac() -> bool:
    return sys.platform == "darwin"


def is_windows() -> bool:
    return sys.platform == "win32"
