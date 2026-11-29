"""
AuraPDF - pytest ortak ayarları
===============================
Testler kullanıcının gerçek AuraPDF ayarlarını (kayıt defteri) okumasın veya değiştirmesin diye
QSettings, uygulama modülleri içe aktarılmadan önce geçici bir INI dosyasına yönlendirilir.
"""

import os
import tempfile

import PyQt6.QtCore as QtCore

_APP_KEYS = ("AuraPDF", "PDFViewer")
_INI = os.path.join(tempfile.mkdtemp(prefix="aurapdf_test_settings_"), "settings.ini")
_RealQSettings = QtCore.QSettings


class IsolatedQSettings(_RealQSettings):
    """AuraPDF/PDFViewer ayarlarını geçici INI'ye yönlendirir; diğer kullanımlara dokunmaz."""

    def __init__(self, *args, **kwargs):
        if tuple(args[:2]) == _APP_KEYS:
            super().__init__(_INI, _RealQSettings.Format.IniFormat)
        else:
            super().__init__(*args, **kwargs)


QtCore.QSettings = IsolatedQSettings

# Testler ağ üzerinden GitHub'a güncelleme sorgusu göndermesin.
_seed = _RealQSettings(_INI, _RealQSettings.Format.IniFormat)
_seed.setValue("auto_check_updates", False)
_seed.sync()
del _seed


# Uygulamadaki gibi: bellek temizliği sırasında uygulama olay filtreleri ayrılır (çökme önlemi)
import sys as _sys  # noqa: E402

_sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.core import app_filter_guard  # noqa: E402

app_filter_guard.install()
