"""
AuraPDF - macOS uygulama menüsü
===============================
macOS'ta her uygulamanın menü çubuğunda kendi adıyla bir menüsü bulunur. Qt, menü rolü
verilen eylemleri oraya taşır: "Ayarlar…" (⌘,) ve "AuraPDF'ten Çık" (⌘Q).
Diğer platformlarda hiçbir şey yapılmaz.

Qt'nin kendi eklediği öğeler (Gizle, Hizmetler, Çık) Qt'nin çeviri dosyasından gelir;
bu yüzden uygulama dilinde `qtbase_<dil>` çevirisi açılışta yüklenir.
"""

import sys

from PyQt6.QtCore import QLibraryInfo, QTimer, QTranslator
from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import QMenuBar

from src.core.i18n import LanguageManager

_QT_SETTINGS_TITLES = ("Settings…", "Settings...", "Preferences…", "Preferences...")


def install_qt_translator(app, lang: str):
    """Qt'nin standart metinlerini (macOS uygulama menüsü, standart düğmeler) uygulama diline çevirir.

    Yüklenen çeviriyi döner (uygulama ömrü boyunca canlı tutulmalı); bulunamazsa None."""
    translator = QTranslator(app)
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(f"qtbase_{lang}", path):
        app.installTranslator(translator)
        return translator
    return None


def _localize_settings_item(title: str) -> None:
    """Qt 6, Ayarlar öğesine kendi (çevirisi olmayan) "Settings…" başlığını verir; uygulama diline çevirir."""
    try:
        from AppKit import NSApplication
        main_menu = NSApplication.sharedApplication().mainMenu()
        if main_menu is None or main_menu.numberOfItems() == 0:
            return
        app_menu = main_menu.itemAtIndex_(0).submenu()
        for i in range(app_menu.numberOfItems()):
            item = app_menu.itemAtIndex_(i)
            if str(item.title()) in _QT_SETTINGS_TITLES:
                item.setTitle_(title)
    except Exception:
        pass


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

    # Menü yerel menüye aktarıldıktan sonra başlığı düzelt
    QTimer.singleShot(0, lambda: _localize_settings_item(LanguageManager.tr("settings") + "…"))

    viewer._mac_menu_bar = bar  # uygulama ömrü boyunca canlı tut
    return bar
