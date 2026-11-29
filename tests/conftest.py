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


import gc  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _collect_qt_garbage():
    """Her testin bıraktığı Qt nesnelerini test bitince temizler.

    Onlarca testin çöpü tek seferde toplandığında macOS'ta (offscreen) sip, silinmiş C++
    nesnelerine dokunup Python'u çökertiyordu (segmentation fault). Test başına toplama bunu önler."""
    yield
    gc.collect()
