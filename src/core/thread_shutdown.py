"""
AuraPDF - Çıkışta çalışan iş parçacıklarını durdurma
====================================================
Bir pencereye bağlı (ebeveynli) QThread hâlâ çalışırken pencere yok edilirse Qt süreci sonlandırır:
"QThread: Destroyed while thread is still running" (SIGABRT, macOS'ta "beklenmedik şekilde kapandı").
Uygulamadan çıkarken bu, AI analizi, sayfa çizimi veya dönüştürme sürerken olur.

Çıkışta tüm pencerelerin ve uygulamanın altındaki çalışan iş parçacıklarına durma isteği gönderilir
(varsa `abort()`, ardından `requestInterruption()` ve `quit()`), sonra her biri beklenir. Süre içinde
bitmeyenler ebeveyninden ayrılıp canlı tutulur ve Python'un çıkışta C++ nesnelerini silmesi kapatılır;
böylece yok edilmeden süreçle birlikte sonlanırlar.
"""

from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QApplication

_ORPHANS: list = []  # süresinde bitmeyen iş parçacıkları: süreç bitene kadar canlı tutulur


def _running_threads():
    app = QApplication.instance()
    if app is None:
        return []
    roots = [app] + list(app.topLevelWidgets())
    seen, result = set(), []
    for root in roots:
        try:
            children = root.findChildren(QThread)
        except RuntimeError:
            continue
        for t in children:
            try:
                if id(t) not in seen and t.isRunning():
                    seen.add(id(t))
                    result.append(t)
            except RuntimeError:
                pass
    return result


def stop_running_threads(wait_ms: int = 3000) -> None:
    threads = _running_threads()
    for t in threads:
        try:
            abort = getattr(t, "abort", None)
            if callable(abort):
                abort()
            t.requestInterruption()
            t.quit()
        except Exception:
            pass
    leftovers = []
    for t in threads:
        try:
            if not t.wait(wait_ms):
                leftovers.append(t)
        except RuntimeError:
            pass
    if leftovers:
        for t in leftovers:
            try:
                t.setParent(None)  # pencere silinirken birlikte yok edilmesin
                _ORPHANS.append(t)
            except RuntimeError:
                pass
        try:
            from PyQt6 import sip
            sip.setdestroyonexit(False)  # çıkışta çalışan iş parçacığı nesnesini silme
        except Exception:
            pass
