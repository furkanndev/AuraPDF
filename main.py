"""
AuraPDF
=======
Ana Uygulama Giriş Noktası (Application Entrypoint)

Bu dosya, AuraPDF uygulamasının ana çalıştırma dosyasıdır.
"""

import sys
import os

# src paketinin ve çalışma dizininin Python path'inde bulunmasını sağla
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

import faulthandler
import traceback


def _crash_log_path() -> str:
    """Çökme günlüğü için yazılabilir yol (%LOCALAPPDATA%\\AuraPDF\\logs).

    Kurulu sürümde uygulama klasörü (Program Files) yazılamaz; bu yüzden
    günlük asla uygulama klasörüne yazılmaz.
    """
    try:
        from src.core.logger import get_log_path
        return get_log_path("crash_debug.log")
    except Exception:
        import tempfile
        return os.path.join(tempfile.gettempdir(), "AuraPDF_crash_debug.log")


# C/C++ seviyesindeki çökmeleri (access violation vb.) dosyaya yazdır.
# Pencereli (--windowed) sürümde sys.stderr None olduğundan doğrudan dosya kullanılır.
_FAULT_LOG_FILE = None
try:
    _FAULT_LOG_FILE = open(_crash_log_path().replace("crash_debug.log", "native_crash.log"), "a", encoding="utf-8")
    faulthandler.enable(file=_FAULT_LOG_FILE, all_threads=True)
except Exception:
    try:
        if sys.stderr is not None:
            faulthandler.enable()
    except Exception:
        pass

def _global_excepthook(exc_type, exc_val, exc_tb):
    try:
        with open(_crash_log_path(), "a", encoding="utf-8") as f:
            f.write("\n=== AuraPDF Unhandled Exception ===\n")
            traceback.print_exception(exc_type, exc_val, exc_tb, file=f)
            f.flush()
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc_val, exc_tb)

sys.excepthook = _global_excepthook

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

# Sistem tepsisi yardımcısı (`--tray`): pencere açmadan Ctrl+Alt sürükle-bırak tekerleğini
# sağlar. Ağır arayüz modülleri (viewer vb.) yüklenmeden önce başlatılır; böylece yardımcı
# hafif kalır ve oturum açılışını geciktirmez.
if __name__ == "__main__" and "--tray" in sys.argv:
    from src.core.drag_wheel_service import run_tray_app
    sys.exit(run_tray_app(QApplication(sys.argv)))

# Gerekli ana bileşenleri doğrudan aktar
from src.core.i18n import LanguageManager
from src.ui.icons import AuraIconFactory
from src.viewer import AuraPDFViewer

# Diğer sınıfları geriye dönük uyumluluk (backward compatibility) için ihtiyaç anında tembel yükle (Lazy load)
_LAZY_EXPORTS = {
    "AuraIconFactory": ("src.ui.icons", "AuraIconFactory"),
    "AuraPDFViewer": ("src.viewer", "AuraPDFViewer"),
    "AuraTabWidget": ("src.ui.widgets", "AuraTabWidget"),
    "AuraSearchBar": ("src.ui.widgets", "AuraSearchBar"),
    "AuraLaserPointerItem": ("src.document.tab_document", "AuraLaserPointerItem"),
    "AuraMeasurementItem": ("src.document.tab_document", "AuraMeasurementItem"),
    "AuraPrintDialog": ("src.ui.dialogs.print_dialog", "AuraPrintDialog"),
    "AuraSettingsDialog": ("src.ui.dialogs.settings_dialog", "AuraSettingsDialog"),
    "AuraDocumentPropertiesDialog": ("src.ui.dialogs.document_properties_dialog", "AuraDocumentPropertiesDialog"),
    "CursorFactory": ("src.ui.cursors", "CursorFactory"),
    "EditableInlineTextItem": ("src.ui.widgets", "EditableInlineTextItem"),
    "ThumbnailsDock": ("src.ui.widgets", "ThumbnailsDock"),
    "SelectionSettingsPopup": ("src.ui.popups", "SelectionSettingsPopup"),
    "TextSettingsPopup": ("src.ui.popups", "TextSettingsPopup"),
    "TextPreviewWidget": ("src.ui.popups", "TextPreviewWidget"),
    "StrokePreviewWidget": ("src.ui.popups", "StrokePreviewWidget"),
    "ToolSettingsPopup": ("src.ui.popups", "ToolSettingsPopup"),
    "FloatingHUDPreview": ("src.ui.popups", "FloatingHUDPreview"),
    "PointerSettingsPopup": ("src.ui.popups", "PointerSettingsPopup"),
    "get_ebook_convert_path": ("src.ui.dialogs.toolbox_dialogs", "get_ebook_convert_path"),
    "EbookConversionThread": ("src.ui.dialogs.toolbox_dialogs", "EbookConversionThread"),
    "PDFMergeListWidget": ("src.ui.dialogs.toolbox_dialogs", "PDFMergeListWidget"),
    "PDFMergeDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFMergeDialog"),
    "PDFSplitDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFSplitDialog"),
    "PDFToEbookDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFToEbookDialog"),
    "PDFToWordDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFToWordDialog"),
    "PDFToPowerPointDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFToPowerPointDialog"),
    "PDFToExcelDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFToExcelDialog"),
    "PDFEncryptDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFEncryptDialog"),
    "PDFPasswordRecoveryDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFPasswordRecoveryDialog"),
    "PDFWatermarkDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFWatermarkDialog"),
    "PDFBackgroundDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFBackgroundDialog"),
    "PDFPasswordDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFPasswordDialog"),
    "PDFOrganizePagesDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFOrganizePagesDialog"),
    "PDFReorderPagesDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFReorderPagesDialog"),
    "PDFPageNumberDialog": ("src.ui.dialogs.toolbox_dialogs", "PDFPageNumberDialog"),
    "PDFContentEditorDialog": ("src.ui.dialogs.pdf_content_editor_dialog", "PDFContentEditorDialog"),
    "PDFSignatureDialog": ("src.ui.dialogs.pdf_signature_dialog", "PDFSignatureDialog"),
    "PDFCompareDialog": ("src.ui.dialogs.pdf_compare_dialog", "PDFCompareDialog"),
    "PDFRedactionDialog": ("src.ui.dialogs.pdf_redaction_dialog", "PDFRedactionDialog"),
    "PDFScanOCRDialog": ("src.ui.dialogs.pdf_ocr_dialog", "PDFScanOCRDialog"),
    "PDFTabDocument": ("src.document.tab_document", "PDFTabDocument"),
    "PDFTableItem": ("src.document.media_items", "PDFTableItem"),
    "PDFResizableImageItem": ("src.document.media_items", "PDFResizableImageItem"),
    "PDFAudioItem": ("src.document.media_items", "PDFAudioItem"),
    "PDFVideoItem": ("src.document.media_items", "PDFVideoItem"),
    "TableInsertDialog": ("src.ui.dialogs.media_dialogs", "TableInsertDialog"),
    "EmojiGifPickerDialog": ("src.ui.dialogs.media_dialogs", "EmojiGifPickerDialog"),
    "ImageInsertDialog": ("src.ui.dialogs.media_dialogs", "ImageInsertDialog"),
    "AudioRecordDialog": ("src.ui.dialogs.media_dialogs", "AudioRecordDialog"),
    "VideoInsertDialog": ("src.ui.dialogs.media_dialogs", "VideoInsertDialog"),
    "PDFCompressDialog": ("src.ui.dialogs.pdf_compress_dialog", "PDFCompressDialog"),
    "KeyboardShortcutsDialog": ("src.ui.dialogs.shortcuts_dialog", "KeyboardShortcutsDialog"),
    "PDFCompressor": ("src.core.pdf_compressor", "PDFCompressor"),
}

__all__ = [
    "LanguageManager", "AuraIconFactory", "CursorFactory",
    "AuraPDFViewer", "AuraTabWidget",
    "AuraSearchBar",
    "EditableInlineTextItem",
    "ThumbnailsDock", "SelectionSettingsPopup",
    "TextSettingsPopup", "TextPreviewWidget", "StrokePreviewWidget",
    "ToolSettingsPopup", "FloatingHUDPreview", "PointerSettingsPopup",
    "AuraPrintDialog", "AuraSettingsDialog",
    "AuraDocumentPropertiesDialog",
    "get_ebook_convert_path", "EbookConversionThread",
    "PDFMergeListWidget", "PDFMergeDialog", "PDFSplitDialog", "PDFToEbookDialog",
    "PDFToWordDialog", "PDFToPowerPointDialog", "PDFToExcelDialog",
    "PDFEncryptDialog", "PDFPasswordRecoveryDialog", "PDFWatermarkDialog",
    "PDFBackgroundDialog", "PDFPasswordDialog",
    "PDFOrganizePagesDialog", "PDFReorderPagesDialog", "PDFPageNumberDialog",
    "PDFContentEditorDialog", "PDFSignatureDialog", "PDFCompareDialog",
    "PDFRedactionDialog", "PDFScanOCRDialog",
    "PDFTabDocument", "AuraLaserPointerItem",
    "AuraMeasurementItem",
    "PDFTableItem", "PDFResizableImageItem", "PDFAudioItem", "PDFVideoItem",
    "TableInsertDialog", "EmojiGifPickerDialog", "ImageInsertDialog",
    "AudioRecordDialog", "VideoInsertDialog",
    "PDFCompressDialog", "KeyboardShortcutsDialog", "PDFCompressor"
]


def __getattr__(name):
    if name in _LAZY_EXPORTS:
        mod_name, attr_name = _LAZY_EXPORTS[name]
        import importlib
        mod = importlib.import_module(mod_name)
        val = getattr(mod, attr_name)
        globals()[name] = val
        return val
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


try:
    from PyQt6.QtNetwork import QLocalServer, QLocalSocket
    HAS_LOCAL_IPC = True
except ImportError:
    HAS_LOCAL_IPC = False

SERVER_NAME = "AuraPDF_SingleInstance_App_Server"


def _server_name() -> str:
    from src.core.platform import local_server_name
    return local_server_name(SERVER_NAME)


def get_pdf_paths_from_args(args) -> list:
    """Komut satırından veya dosya ilişkilendirmesinden gelen geçerli PDF dosya yollarını ayıklar."""
    pdf_files = []
    unmatched = []
    for arg in args:
        if not arg:
            continue
        cleaned = arg.strip().strip('"').strip("'").strip()
        if not cleaned:
            continue
        norm = os.path.normpath(cleaned)
        if os.path.isfile(norm):
            abs_p = os.path.abspath(norm)
            if abs_p not in pdf_files:
                pdf_files.append(abs_p)
        else:
            unmatched.append(cleaned)

    # Eğer boşluklu dosya yolu tırnaksız olarak birden fazla argümana bölünmüşse birleştirmeyi dene
    if unmatched and not pdf_files:
        joined = os.path.normpath(" ".join(unmatched))
        if os.path.isfile(joined):
            abs_p = os.path.abspath(joined)
            pdf_files.append(abs_p)

    return pdf_files


def activate_window(window):
    """Pencereyi simge durumundan çıkarır ve tam ekran (maximized) olarak en öne getirir."""
    if sys.platform == "darwin":
        # macOS: kullanıcının pencere boyutu ve tam ekran alanı korunur; yalnızca öne getirilir
        try:
            if window.isMinimized():
                window.showNormal()
            else:
                window.show()
            window.raise_()
            window.activateWindow()
            from src.core.platform.wheel_input_mac import activate_self
            activate_self()
        except Exception:
            pass
        return
    try:
        window.setWindowState(
            window.windowState() & ~Qt.WindowState.WindowMinimized | Qt.WindowState.WindowActive | Qt.WindowState.WindowMaximized
        )
        window.showMaximized()
        window.raise_()
        window.activateWindow()
        if sys.platform == "win32":
            import ctypes
            hwnd = int(window.winId())
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        elif sys.platform == "darwin":
            from src.core.platform.wheel_input_mac import activate_self
            activate_self()
    except Exception:
        pass


def _silence_system_sounds():
    """Qt'nin uyarı bip sesini (QApplication.beep) sessize alır.

    NOT: Önceki sürüm user32!MessageBeep fonksiyonunu bellekte VirtualProtect ile
    yamalıyordu. Bu davranış antivirüs yazılımlarınca zararlı kod olarak
    işaretlenebildiği için kaldırıldı. Windows sistem sesleri yalnızca
    süreç-içi Python seviyesinde susturulur.
    """
    try:
        from PyQt6.QtWidgets import QApplication
        QApplication.beep = staticmethod(lambda: None)
    except Exception:
        pass

    try:
        import winsound
        winsound.MessageBeep = lambda *args, **kwargs: None
    except Exception:
        pass


def prepare_quit(server, thread_wait_ms: int = 3000) -> None:
    """Uygulama kapanırken: yerel sunucuyu kapat, çalışan iş parçacıklarını durdur, denetimleri bekle.

    Sunucu açık kalırsa bekleme sırasında çift tıklanan bir PDF kapanan örneğe gönderilip kaybolur;
    kapalıysa yeni tıklama yeni bir örnek başlatır. Pencereyle birlikte yok edilen çalışan bir QThread
    süreci çökerttiği için (AI analizi, sayfa çizimi, dönüştürme) hepsi burada durdurulur."""
    if server is not None:
        try:
            server.close()
        except RuntimeError:
            pass
    from src.core.thread_shutdown import stop_running_threads
    stop_running_threads(thread_wait_ms)
    from src.core import updater
    updater.wait_for_active_checkers()


def parse_wheel_args(args):
    """`--wheel <eylem> <dosya...>` bayrağını ayırır. Döner: (eylem veya None, kalan argümanlar)."""
    args = list(args)
    if "--wheel" in args:
        i = args.index("--wheel")
        if i + 1 < len(args):
            return args[i + 1], args[:i] + args[i + 2:]
        return None, args[:i]
    return None, args


def finish_headless_wheel(app, viewer):
    """Başsız tekerlek eyleminden sonra: belge açıldıysa pencereyi göster, yoksa uygulamadan çık."""
    viewer._wheel_active = max(0, getattr(viewer, "_wheel_active", 1) - 1)
    if viewer._wheel_active > 0:
        return  # başka bir tekerlek penceresi hâlâ açık
    try:
        from src.document.tab_document import PDFTabDocument
        tabs = viewer.tab_widget
        has_docs = any(isinstance(tabs.widget(i), PDFTabDocument) for i in range(tabs.count()))
    except Exception:
        has_docs = False
    if has_docs:
        viewer._wheel_headless = False
        app.setQuitOnLastWindowClosed(True)
        if viewer.recovery_store is None:
            viewer.start_autosave()
        activate_window(viewer)
    elif getattr(viewer, "_wheel_headless", False):
        app.quit()


def main():
    if any(arg in sys.argv for arg in ("--clean-shell", "--uninstall-cleanup")):
        try:
            from src.core.shell_integration import remove_pdf_shell_integration
            remove_pdf_shell_integration()
        except Exception:
            pass
        sys.exit(0)

    _silence_system_sounds()
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("aurapdf.app")
        except Exception:
            pass

        # Windows Per-Monitor V2 DPI Awareness ayarla
        # Bu ayar, Windows'un uygulamayı bulanık bitmap ölçeklemesiyle (blurry bitmap stretching)
        # bozmasını engeller ve tüm ekranlarda kristal netliğinde vektörel çizim sağlar.
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
        except Exception:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass

    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
    os.environ["QT_SCALE_FACTOR_ROUNDING_POLICY"] = "PassThrough"

    try:
        QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass

    app = QApplication(sys.argv)

    # Bellek temizliği sırasında uygulama olay filtrelerinin çökmesini önle (bkz. app_filter_guard)
    from src.core import app_filter_guard
    app_filter_guard.install(app)

    # macOS: Finder'dan açılan PDF'ler komut satırıyla değil QFileOpenEvent ile gelir.
    # Toplayıcı hemen kurulur; pencere hazır olana kadar gelen dosyalar sırada bekler.
    file_open_collector = None
    if sys.platform == "darwin":
        from src.core.platform.file_open import FileOpenCollector
        file_open_collector = FileOpenCollector(app)
        app.installEventFilter(file_open_collector)

    # Sürükle-bırak tekerleği yardımcısı kapanmışsa (ör. tepsiden çıkış) geri getir.
    # Yalnızca kurulu sürümde; geliştirme ortamında arka plan süreci başlatılmaz.
    if getattr(sys, "frozen", False):
        from src.core.drag_wheel_service import ensure_helper_running
        ensure_helper_running()

    from src.ui.ui_style import install_stylesheet_shaper
    install_stylesheet_shaper()
    from PyQt6.QtCore import QSettings
    settings = QSettings("AuraPDF", "PDFViewer")
    if sys.platform == "darwin":
        # macOS uygulama menüsündeki Qt öğeleri (Gizle, Hizmetler, Çık) uygulama dilinde görünsün
        from src.ui.mac_menu import install_qt_translator
        app._aura_qt_translator = install_qt_translator(app, str(settings.value("language", "tr")))
    try:
        raw_font_size = settings.value("app_font_size", 10)
        saved_font_size = int(raw_font_size) if raw_font_size is not None else 10
        if saved_font_size <= 0:
            saved_font_size = 10
    except Exception:
        saved_font_size = 10
    f = app.font()
    f.setPointSize(saved_font_size)
    app.setFont(f)
    app.setStyleSheet(f"""
        QWidget {{
            font-size: {saved_font_size}pt;
        }}
        QDialog {{
            font-size: {saved_font_size}pt;
        }}
        QMenu {{
            font-size: {saved_font_size}pt;
        }}
        QMenu::item {{
            font-size: {saved_font_size}pt;
        }}
        QToolTip {{
            font-size: {max(9, saved_font_size - 1)}pt;
        }}
    """)
    app_icon = AuraIconFactory.icon_app()
    app.setWindowIcon(app_icon)

    from src.ui.animations import AuraMotion
    AuraMotion.install(app)

    # Windows Dosya Gezgini PDF kucuk resim onizlemesi (temiz, sag-alt rozetsiz)
    # Yalnızca paketlenmiş/kurulu sürümde çalıştırılır (geliştirme ortamında sisteme müdahale edilmez)
    if getattr(sys, "frozen", False):
        try:
            from src.core.shell_integration import ensure_pdf_shell_integration
            ensure_pdf_shell_integration()
        except Exception:
            pass

    # 1. Argümanlardan açılacak dosyaları tespit et (çift tıklanan PDF kitapları)
    wheel_action, rest_args = parse_wheel_args(sys.argv[1:])
    files_to_open = get_pdf_paths_from_args(rest_args)

    # 2. Single-Instance Kontrolü: Uygulama zaten açıksa, dosyayı açık olan pencereye gönderip çık
    if HAS_LOCAL_IPC:
        client_socket = QLocalSocket()
        client_socket.connectToServer(_server_name())
        if client_socket.waitForConnected(60):
            payload = "\n".join(files_to_open) if files_to_open else "__ACTIVATE__"
            client_socket.write(payload.encode("utf-8"))
            client_socket.flush()
            client_socket.waitForBytesWritten(1000)
            client_socket.disconnectFromServer()
            sys.exit(0)

    # 3. Ana Uygulama Penceresini Başlat
    viewer = AuraPDFViewer()

    # Dosya ilişkilendirmesiyle çift tıklanan PDF'leri doğrudan yeni sekme olarak aç
    # (tekerlekten gelen birleştir/böl/dönüştür eyleminde dosya sekme olarak açılmaz)
    if not wheel_action:
        for file_path in files_to_open:
            viewer.add_pdf_tab(file_path)

    wheel_headless = bool(wheel_action and files_to_open)
    viewer._wheel_headless = wheel_headless
    if wheel_headless:
        # Tekerlekten gelen eylem: ana pencere açılmaz, yalnızca ilgili pencere gösterilir.
        # Eylem sonunda açık belge yoksa uygulama kapanır; belge açıldıysa pencere gösterilir.
        from PyQt6.QtCore import QTimer
        from src.ui.drag_wheel import run_wheel_action
        app.setQuitOnLastWindowClosed(False)

        viewer._wheel_active = 1

        def _run_headless_wheel():
            try:
                run_wheel_action(viewer, wheel_action, files_to_open)
            finally:
                finish_headless_wheel(app, viewer)

        QTimer.singleShot(0, _run_headless_wheel)
    else:
        # Pencereyi tam ekran (maximized) olarak aç
        viewer.showMaximized()
        # Çökme kurtarması: önceki oturumun sekmeleri geri geldikten (250 ms) sonra sorulur
        from PyQt6.QtCore import QTimer
        viewer.start_autosave()
        QTimer.singleShot(1000, viewer.offer_recovery)

    if sys.platform == "darwin":
        from src.ui.mac_menu import install_mac_app_menu
        install_mac_app_menu(viewer)

    if file_open_collector is not None:
        def _open_from_finder(path):
            # Başsız (tekerlek) kipteyken Finder'dan açılan dosya tam uygulamaya döndürür
            if getattr(viewer, "_wheel_headless", False):
                viewer._wheel_headless = False
                app.setQuitOnLastWindowClosed(True)
                viewer.start_autosave()
            viewer.add_pdf_tab(path)
            activate_window(viewer)

        file_open_collector.attach(_open_from_finder)

    # 4. Yerel Sunucuyu Başlat (Sonradan çift tıklanacak PDF'leri yakalamak için)
    server = None
    if HAS_LOCAL_IPC:
        server = QLocalServer()
        # Olası eski oturumlardan kalan soketi temizle
        QLocalServer.removeServer(_server_name())
        if server.listen(_server_name()):
            def handle_client_connection():
                client = server.nextPendingConnection()
                if not client:
                    return
                if client.waitForReadyRead(1000):
                    raw_data = client.readAll().data().decode("utf-8", errors="ignore")
                    lines = [line.strip() for line in raw_data.splitlines() if line.strip()]
                    if lines and lines[0].startswith("__WHEEL__:"):
                        w_action = lines[0].split(":", 1)[1]
                        w_paths = get_pdf_paths_from_args(lines[1:])
                        headless = getattr(viewer, "_wheel_headless", False)
                        if not headless:
                            activate_window(viewer)
                        if w_paths:
                            from PyQt6.QtCore import QTimer
                            from src.ui.drag_wheel import run_wheel_action

                            viewer._wheel_active = getattr(viewer, "_wheel_active", 0) + 1

                            def _run_wheel(a=w_action, ps=w_paths):
                                try:
                                    run_wheel_action(viewer, a, ps)
                                finally:
                                    if headless:
                                        finish_headless_wheel(app, viewer)
                            QTimer.singleShot(0, _run_wheel)
                        client.disconnectFromServer()
                        return
                    # Normal açma isteği: başsız (tekerlek) kipteyse tam uygulamaya dönüş
                    if getattr(viewer, "_wheel_headless", False):
                        viewer._wheel_headless = False
                        app.setQuitOnLastWindowClosed(True)
                    for item in lines:
                        if item != "__ACTIVATE__":
                            paths = get_pdf_paths_from_args([item])
                            for p in paths:
                                viewer.add_pdf_tab(p)
                    activate_window(viewer)
                client.disconnectFromServer()

            server.newConnection.connect(handle_client_connection)
            viewer._local_server = server

    app.aboutToQuit.connect(lambda: prepare_quit(server))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()