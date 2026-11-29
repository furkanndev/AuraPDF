"""
AuraPDF - macOS dosya açma olayları
===================================
macOS, Finder'da çift tıklanan veya "Birlikte Aç" ile seçilen dosyaları komut satırı
argümanı olarak değil, uygulamaya `QFileOpenEvent` olarak gönderir. Olay ana pencere
oluşmadan önce (uygulama açılırken) de gelebilir; bu yüzden yollar, bir işleyici
bağlanana kadar sırada tutulur.
"""

import os
from typing import Callable, List, Optional

from PyQt6.QtCore import QEvent, QObject, pyqtSignal


class FileOpenCollector(QObject):
    file_requested = pyqtSignal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._pending: List[str] = []
        self._attached = False

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt adı)
        if event.type() != QEvent.Type.FileOpen:
            return False
        path = event.file() or event.url().toLocalFile()
        if not path or not path.lower().endswith(".pdf") or not os.path.isfile(path):
            return False
        path = os.path.abspath(path)
        if self._attached:
            self.file_requested.emit(path)
        else:
            self._pending.append(path)
        return True

    def attach(self, handler: Callable[[str], None]) -> None:
        """Bekleyen yolları sırayla işleyiciye verir ve sonraki olayları ona bağlar."""
        pending, self._pending = self._pending, []
        for path in pending:
            handler(path)
        self.file_requested.connect(handler)
        self._attached = True
