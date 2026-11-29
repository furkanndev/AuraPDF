"""
AuraPDF - macOS gizlilik izinleri
=================================
macOS mikrofon gibi aygıtlara erişimden önce kullanıcıdan izin ister. İzin sonucu bilinmeden kayda
başlanırsa kayıt sessiz kalır; Info.plist'te kullanım açıklaması yoksa macOS uygulamayı sonlandırır
(açıklama build_setup.mac_info_plist_overrides içinde tanımlıdır).

Windows'ta izin istenmez; geri çağırma hemen True ile çalışır.
"""

import sys
from typing import Callable

from PyQt6.QtCore import QCoreApplication, QMicrophonePermission, Qt

PRIVACY_MICROPHONE_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone"


def request_microphone(callback: Callable[[bool], None], app=None) -> None:
    """Mikrofon iznini denetler, gerekirse ister ve sonucu `callback(izin_verildi)` ile bildirir."""
    if sys.platform != "darwin":
        callback(True)
        return
    app = app or QCoreApplication.instance()
    perm = QMicrophonePermission()
    status = app.checkPermission(perm)
    if status == Qt.PermissionStatus.Granted:
        callback(True)
    elif status == Qt.PermissionStatus.Denied:
        callback(False)  # macOS bir kez reddedilen izni yeniden sormaz; Sistem Ayarları gerekir
    else:
        app.requestPermission(
            perm, lambda p: callback(app.checkPermission(p) == Qt.PermissionStatus.Granted))
