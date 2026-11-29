"""
AuraPDF - macOS oturum açılışında başlatma (LaunchAgent)
========================================================
Windows'taki HKCU\\...\\Run kaydının macOS karşılığı: kullanıcının
~/Library/LaunchAgents klasörüne yazılan bir plist, oturum açılınca
sürükle-bırak tekerleği yardımcısını (`--tray`) başlatır.
"""

import os
import plistlib
from pathlib import Path
from typing import List

LABEL = "com.aurapdf.pro.dragwheel"


def agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def agent_plist(cmd: List[str]) -> dict:
    return {
        "Label": LABEL,
        "ProgramArguments": list(cmd),
        "RunAtLoad": True,
        "ProcessType": "Interactive",
    }


def is_enabled() -> bool:
    return agent_path().is_file()


def set_enabled(enabled: bool, cmd: List[str]) -> bool:
    path = agent_path()
    try:
        if not enabled:
            if path.exists():
                path.unlink()
            return True
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".plist.tmp_save")
        with open(tmp, "wb") as f:
            plistlib.dump(agent_plist(cmd), f)
        os.replace(tmp, path)
        return True
    except OSError:
        return False
