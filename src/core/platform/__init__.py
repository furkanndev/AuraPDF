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


def app_support_dir() -> str:
    """macOS: ~/Library/Application Support/AuraPDF (yoksa oluşturulur)."""
    import os
    path = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "AuraPDF")
    os.makedirs(path, exist_ok=True)
    return path


def local_server_name(name: str) -> str:
    """Tek örnek yerel sunucu adı. macOS'ta TMPDIR'den bağımsız sabit bir soket yolu.

    Qt, macOS'ta yerel sunucu soketini TMPDIR'e koyar; oturum açılışında başlatılan yardımcı farklı
    bir TMPDIR görürse ana uygulamayı bulamaz. Windows'ta ad aynen kalır (adlandırılmış kanal)."""
    if is_mac():
        import os
        path = os.path.join(app_support_dir(), "app.sock")
        if len(path.encode("utf-8")) < 104:  # Unix soket yolu sınırı (sun_path)
            return path
    return name
