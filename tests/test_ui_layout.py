"""
AuraPDF - Yerleşim Testleri
===========================
Üst çubuğun dar pencerede çakışmamasını, pencerelerin içeriği ezmemesini ve ilgili küçük arayüz
düzeltmelerini korur.

Çalıştırma:
    python -m pytest tests/test_ui_layout.py
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pymupdf as fitz
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QLabel, QLineEdit,
                             QPushButton, QRadioButton, QToolButton, QVBoxLayout, QWidget)

from src.core.i18n import LanguageManager
from src.ui.aura_views import AuraHeaderBar
from src.ui.dialog_theme import apply_dialog_theme

CONTROLS = (QLineEdit, QComboBox, QRadioButton, QCheckBox, QPushButton, QAbstractSpinBox)


class LayoutCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.addCleanup(LanguageManager.set_language, LanguageManager.get_language())

    def show(self, widget):
        widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        widget.show()
        self.addCleanup(widget.deleteLater)
        self.addCleanup(widget.close)
        for _ in range(3):
            self.app.processEvents()
        return widget


class HeaderBarTests(LayoutCase):
    def header(self, lang="tr"):
        LanguageManager.set_language(lang)
        host = QWidget()  # çubuk ana penceredeki gibi alt bileşendir
        header = AuraHeaderBar(host)
        header.resize(1920, 50)
        self.show(host)
        self.addCleanup(host.width)  # host yaşadığı sürece çubuk da yaşar
        return header

    def visible(self, header):
        children = header.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
        return [w for w in children if w.isVisible()]

    def test_nothing_overlaps_at_any_window_width(self):
        for lang in ("tr", "en"):
            header = self.header(lang)
            for width in (1920, 1489, 1440, 1366, 1280, 1100, 1024, 900, 800, 1024, 1366, 1920):
                with self.subTest(lang=lang, width=width):
                    header.resize(width, 50)
                    self.app.processEvents()
                    items = self.visible(header)
                    for i, a in enumerate(items):
                        self.assertLessEqual(a.geometry().right(), width)
                        for b in items[i + 1:]:
                            self.assertFalse(a.geometry().intersects(b.geometry()), (a.objectName(), b.objectName()))
                        if isinstance(a, QToolButton):
                            self.assertGreaterEqual(a.width(), a.sizeHint().width(), a.text())

    def test_wide_window_shows_everything(self):
        header = self.header()
        header.resize(800, 50)
        header.resize(1920, 50)
        self.app.processEvents()
        self.assertTrue(all(b.isVisible() for b in header.mode_buttons.values()))
        self.assertTrue(header.lbl_search_text.isVisible())
        self.assertEqual(header.search_pill.width(), 310)

    def test_every_mode_is_reachable_in_a_narrow_window(self):
        header = self.header()
        header.resize(800, 50)
        self.app.processEvents()
        self.assertTrue(header.btn_mode_menu.isVisible())
        chosen = []
        header.modeChanged.connect(chosen.append)
        actions = header.build_mode_menu().actions()
        for action in actions:
            action.trigger()
        self.assertEqual(chosen, list(header.mode_buttons))
        self.assertEqual(header.btn_mode_menu.text(), LanguageManager.tr("nav_esign"))

    def test_language_change_is_measured_again(self):
        header = self.header("en")
        header.resize(1445, 50)
        LanguageManager.set_language("tr")
        header.retranslate_ui()
        self.app.processEvents()
        items = self.visible(header)
        self.assertFalse(any(a.geometry().intersects(b.geometry()) for i, a in enumerate(items) for b in items[i + 1:]))


class DialogFitTests(LayoutCase):
    def assert_not_squeezed(self, dialog):
        for w in dialog.findChildren(QWidget):
            if isinstance(w, CONTROLS) and w.isVisible():
                self.assertGreaterEqual(w.height(), w.minimumSizeHint().height(), (type(w).__name__, w.objectName()))

    def test_real_dialogs_do_not_squeeze_their_controls(self):
        from src.ui.dialogs.document_properties_dialog import AuraDocumentPropertiesDialog
        from src.ui.dialogs.pdf_compress_dialog import PDFCompressDialog
        from src.ui.dialogs.toolbox_dialogs import PDFToExcelDialog, PDFToPowerPointDialog

        class Host(QWidget):
            current_theme = "gray"

            def get_current_tab_doc(self):
                return None

        host = Host()
        self.addCleanup(host.deleteLater)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "belge.pdf")
            with fitz.open() as doc:
                doc.new_page()
                doc.save(path)
            for make in (lambda: PDFCompressDialog(host), lambda: PDFToExcelDialog(host),
                         lambda: PDFToPowerPointDialog(host), lambda: self.properties(AuraDocumentPropertiesDialog, path)):
                dialog = self.show(make())
                with self.subTest(dialog=type(dialog).__name__):
                    self.assert_not_squeezed(dialog)

    def properties(self, cls, path):
        with open(path, "rb") as f:
            doc = fitz.open("pdf", f.read())
        self.addCleanup(doc.close)
        return cls(doc, path)

    def dialog(self, rows):
        dialog = QDialog()
        dialog.setMinimumSize(100, 40)
        dialog.resize(300, 60)
        apply_dialog_theme(dialog)
        layout = QVBoxLayout(dialog)
        for _ in range(rows):
            layout.addWidget(QLineEdit())
        return dialog

    def test_dialog_grows_when_more_controls_appear(self):
        dialog = self.dialog(3)
        extra = [QLineEdit() for _ in range(4)]
        for w in extra:
            w.hide()
            dialog.layout().addWidget(w)
        self.show(dialog)
        before = dialog.height()
        for w in extra:
            w.show()
        for _ in range(3):
            self.app.processEvents()
        self.assertGreater(dialog.height(), before)
        self.assert_not_squeezed(dialog)

    def test_dialog_never_exceeds_the_screen(self):
        dialog = self.show(self.dialog(80))
        self.assertLessEqual(dialog.height(), dialog.screen().availableGeometry().height())

    def test_larger_size_chosen_by_the_dialog_is_kept(self):
        dialog = self.dialog(2)
        dialog.resize(420, 330)
        self.show(dialog)
        self.assertEqual((dialog.width(), dialog.height()), (420, 330))


class SmallFixesTests(LayoutCase):
    def test_ampersand_is_visible_in_shortcut_tabs(self):
        from src.ui.dialogs.shortcuts_dialog import KeyboardShortcutsDialog
        for lang in ("tr", "en"):
            LanguageManager.set_language(lang)
            dialog = KeyboardShortcutsDialog()
            self.addCleanup(dialog.deleteLater)
            names = [c for c, _items in dialog._get_categories()]
            self.assertTrue(any("&" in n for n in names))
            shown = [dialog.tab_widget.tabText(i).replace("&&", "\0").replace("&", "").replace("\0", "&") for i in range(dialog.tab_widget.count())]
            self.assertEqual(shown, names)

    def test_date_is_shown_in_the_interface_language(self):
        from src.ui.dialogs.stamp_dialog import DateStampDialog
        for lang, text in (("tr", "24.12.2026"), ("en", "12/24/2026")):
            LanguageManager.set_language(lang)
            dialog = DateStampDialog()
            self.addCleanup(dialog.deleteLater)
            dialog.date_edit.setDate(QDate(2026, 12, 24))
            self.assertEqual(dialog.date_edit.text(), text)

    def test_leaving_organize_view_clears_the_selected_tool(self):
        from src.viewer import AuraPDFViewer
        with mock.patch.object(AuraPDFViewer, "add_to_recent_files"), tempfile.TemporaryDirectory() as folder:
            viewer = AuraPDFViewer()
            self.addCleanup(viewer.deleteLater)
            path = os.path.join(folder, "belge.pdf")
            with fitz.open() as doc:
                doc.new_page()
                doc.save(path)
            viewer.add_pdf_tab(path)
            for leave in (viewer.switch_to_document_view, viewer.switch_to_home_view):
                viewer.switch_to_organize_view()
                self.assertEqual(viewer.aura_left_sidebar.all_tools_panel.active_tool_id, "organize_pages")
                leave()
                self.assertIsNone(viewer.aura_left_sidebar.all_tools_panel.active_tool_id)
            viewer.close_tab(0)


if __name__ == "__main__":
    unittest.main()
