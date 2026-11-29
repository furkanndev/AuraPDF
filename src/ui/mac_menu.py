"""
AuraPDF - macOS uygulama menüsü
===============================
macOS'ta her uygulamanın menü çubuğunda kendi adıyla bir menüsü bulunur. Qt, menü rolü
verilen eylemleri oraya taşır: "Ayarlar…" (⌘,) ve "AuraPDF'ten Çık" (⌘Q).
Diğer platformlarda hiçbir şey yapılmaz.
"""

import sys

from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import QMenuBar

from src.core.i18n import LanguageManager


def install_mac_app_menu(viewer):
    """Ebeveynsiz (genel) menü çubuğunu kurar ve döner; macOS dışında None döner."""
    if sys.platform != "darwin":
        return None

    bar = QMenuBar(None)
    menu = bar.addMenu(LanguageManager.tr("mac_menu_app"))

    act_settings = QAction(LanguageManager.tr("settings"), menu)
    act_settings.setMenuRole(QAction.MenuRole.PreferencesRole)
    act_settings.setShortcut(QKeySequence(QKeySequence.StandardKey.Preferences))
    act_settings.triggered.connect(lambda: viewer.open_settings_dialog())
    menu.addAction(act_settings)

    act_quit = QAction(LanguageManager.tr("tray_quit"), menu)
    act_quit.setMenuRole(QAction.MenuRole.QuitRole)
    act_quit.setShortcut(QKeySequence(QKeySequence.StandardKey.Quit))
    act_quit.triggered.connect(viewer.close)
    menu.addAction(act_quit)

    viewer._mac_menu_bar = bar  # uygulama ömrü boyunca canlı tut
    return bar
