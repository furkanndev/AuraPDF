"""
AuraPDF - Çökme sonrası kurtarma deposu
=======================================
Kaydedilmemiş belgelerin kopyaları kullanıcının kendi uygulama verisi klasöründe tutulur:
  <kök>/<oturum>/lock          oturum yaşadığı sürece kilitlidir
  <kök>/<oturum>/<belge>.pdf   belgenin kopyası (parolalı belge parolalı yazılır)
  <kök>/<oturum>/<belge>.json  özgün yol, başlık ve sayfa

Kilidi düşmüş bir oturum klasörü, düzgün kapanmamış bir oturumdur. Asıl dosyalara hiç dokunulmaz.
"""

import json
import os
import shutil
import sys
import threading
import uuid
from typing import Any, Dict, List, Optional

from PyQt6.QtCore import QLockFile

from src.core.logger import logger


def default_recovery_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        return os.path.join(base, "AuraPDF", "recovery")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/AuraPDF/Recovery")
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "AuraPDF", "recovery")


def _lock_for(folder: str) -> QLockFile:
    lock = QLockFile(os.path.join(folder, "lock"))
    lock.setStaleLockTime(0)  # süreye göre değil, yalnızca sahibi ölmüşse geçersiz sayılır
    return lock


class RecoveryStore:
    def __init__(self, root: str):
        self.root = root
        self.folder = os.path.join(root, uuid.uuid4().hex)
        self._lock: Optional[QLockFile] = None
        self._io = threading.Lock()
        self._current: Dict[str, object] = {}
        self._threads: List[threading.Thread] = []

    def write(self, key: str, data: bytes, meta: Dict[str, Any]) -> None:
        """Kopyayı arka planda yazar; aynı belgenin daha yeni yazımı veya silinmesi eskisini geçersiz kılar."""
        if self._lock is None:
            os.makedirs(self.folder, exist_ok=True)
            self._lock = _lock_for(self.folder)
            self._lock.tryLock(0)
        token = self._current[key] = object()
        self._threads = [t for t in self._threads if t.is_alive()]
        thread = threading.Thread(target=self._write, args=(key, token, data, meta), daemon=True)
        self._threads.append(thread)
        thread.start()

    def _write(self, key: str, token: object, data: bytes, meta: Dict[str, Any]) -> None:
        with self._io:
            if self._current.get(key) is not token:
                return
            try:
                for ext, content in ((".pdf", data), (".json", json.dumps(meta).encode("utf-8"))):
                    path = os.path.join(self.folder, key + ext)
                    with open(path + ".tmp_save", "wb") as f:
                        f.write(content)
                    os.replace(path + ".tmp_save", path)
            except OSError as e:
                logger.warning("Recovery snapshot could not be written: %s", e)

    def has(self, key: str) -> bool:
        return os.path.isfile(os.path.join(self.folder, key + ".json"))

    def discard(self, key: str) -> None:
        self._current.pop(key, None)
        with self._io:
            self._delete(self.folder, key)

    @staticmethod
    def _delete(folder: str, key: str) -> None:
        for ext in (".json", ".pdf", ".json.tmp_save", ".pdf.tmp_save"):
            try:
                os.remove(os.path.join(folder, key + ext))
            except FileNotFoundError:
                pass
            except OSError as e:
                logger.warning("Recovery snapshot could not be removed: %s", e)

    def wait(self) -> None:
        for thread in self._threads:
            thread.join()

    def release(self) -> None:
        """Yalnızca kilidi bırakır; kopyalar sonraki açılışta kurtarılabilir kalır."""
        if self._lock is not None:
            self._lock.unlock()
            self._lock = None

    def close(self) -> None:
        """Düzgün kapanış: bu oturumun kopyalarına artık gerek yoktur."""
        self._current.clear()
        self.wait()
        self.release()
        shutil.rmtree(self.folder, ignore_errors=True)

    def orphans(self) -> List[Dict[str, Any]]:
        """Düzgün kapanmamış oturumlardan kalan belgeler."""
        found: List[Dict[str, Any]] = []
        if not os.path.isdir(self.root):
            return found
        for name in sorted(os.listdir(self.root)):
            folder = os.path.join(self.root, name)
            if folder == self.folder or not os.path.isdir(folder):
                continue
            lock = _lock_for(folder)
            if not lock.tryLock(0):
                continue
            for entry in sorted(os.listdir(folder)):
                key, ext = os.path.splitext(entry)
                pdf = os.path.join(folder, key + ".pdf")
                if ext != ".json" or not os.path.isfile(pdf):
                    continue
                try:
                    with open(os.path.join(folder, entry), encoding="utf-8") as f:
                        meta = json.load(f)
                except (OSError, ValueError) as e:
                    logger.warning("Recovery record could not be read: %s", e)
                    continue
                found.append({**meta, "key": key, "folder": folder, "file": pdf})
            lock.unlock()
        return found

    def remove(self, item: Dict[str, Any]) -> None:
        self._delete(item["folder"], item["key"])
        try:
            os.rmdir(item["folder"])
        except OSError:
            pass  # klasörde kurtarılmayı bekleyen başka belge var
