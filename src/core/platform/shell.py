"""
AuraPDF - Dosyayı açma ve dosya yöneticisinde gösterme
======================================================
`os.startfile` ve `explorer /select` yalnızca Windows'ta vardır. Bu yardımcılar her platformda
çalışır: dosyayı varsayılan uygulamasıyla açar (QDesktopServices) ve dosyayı Gezgin'de / Finder'da
seçili olarak gösterir.
"""

import os
import subprocess
import sys

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices


def open_path(path: str) -> bool:
    """Dosyayı sistemin varsayılan uygulamasıyla açar. Açılamazsa False döner."""
    if not path or not os.path.exists(path):
        return False
    return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(path))))


def reveal_in_file_manager(path: str) -> bool:
    """Dosyayı Gezgin'de (Windows) veya Finder'da (macOS) seçili olarak gösterir."""
    if not path or not os.path.exists(path):
        return False
    path = os.path.abspath(path)
    try:
        if sys.platform == "win32":
            subprocess.Popen(f'explorer /select,"{path}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            return open_path(os.path.dirname(path))
        return True
    except OSError:
        return False
