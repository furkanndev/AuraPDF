"""
AuraPDF - Bellek temizliği sırasında uygulama olay filtresi koruması
====================================================================
Sorun: Uygulama genelinde kurulan Python olay filtreleri (`QApplication.installEventFilter`) her
olayda hedef nesneyi Python'a çevirir. Python'un döngüsel bellek temizliği sahipsiz bir pencere
ağacını yok ederken Qt, alt pencereler için `Destroy` olayı gönderir; Python sarmalayıcısı zaten
silinmiş bir alt pencere çevrilirken sip boş işaretçiye erişir ve süreç çöker (SIGSEGV):

    gc_collect_main → sipWrapper_dealloc → ~QWidget → deleteChildren → ~QWidget → sendEvent
    → sendThroughApplicationEventFilters → <Python>.eventFilter → sip_api_convert_from_type

Çözüm: Uygulama filtreleri kaydedilir; bellek temizliği başlarken (yalnızca ana iş parçacığında)
çıkarılır, bitince aynı sırayla geri takılır. Temizlik sırasında hiçbir kullanıcı girdisi
işlenmediği için filtrelerin kısa süre devre dışı kalması davranışı değiştirmez.

Kayıt, `QApplication.installEventFilter` / `removeEventFilter` sarmalanarak tutulur; böylece mevcut
ve gelecekteki tüm çağrı yerleri ayrıca değiştirilmeden korunur.
"""

import gc
import threading

from PyQt6.QtWidgets import QApplication

_filters: list = []
_detached = False
_orig_install = None
_orig_remove = None


def _install_filter(self, obj):
    if obj not in _filters:
        _filters.append(obj)
    return _orig_install(self, obj)


def _remove_filter(self, obj):
    if obj in _filters:
        _filters.remove(obj)
    return _orig_remove(self, obj)


def _on_gc(phase, _info) -> None:
    """gc.callbacks işleyicisi: temizlik boyunca uygulama filtrelerini ayırır."""
    global _detached
    if threading.current_thread() is not threading.main_thread():
        return  # GUI nesnelerine yalnızca ana iş parçacığından dokunulur
    app = QApplication.instance()
    if app is None or _orig_install is None:
        return
    if phase == "start":
        if _detached:
            return
        for f in list(_filters):
            try:
                _orig_remove(app, f)
            except RuntimeError:  # C++ nesnesi zaten silinmiş
                _filters.remove(f)
        _detached = True
    elif _detached:
        _detached = False
        for f in list(_filters):
            try:
                _orig_install(app, f)
            except RuntimeError:
                _filters.remove(f)


def install(app=None) -> None:
    """Korumayı bir kez kurar. Uygulama filtrelerinden önce çağrılmalıdır."""
    global _orig_install, _orig_remove
    if _orig_install is None:
        _orig_install = QApplication.installEventFilter
        _orig_remove = QApplication.removeEventFilter
        QApplication.installEventFilter = _install_filter
        QApplication.removeEventFilter = _remove_filter
    if _on_gc not in gc.callbacks:
        gc.callbacks.append(_on_gc)
