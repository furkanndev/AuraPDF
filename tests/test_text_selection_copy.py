"""PDF üzerinde fareyle seçilen metnin klavye kısayoluyla (Ctrl+C) kopyalanması.

Pencere düzeyindeki Ctrl+C kısayolu, tuşu belge görünümünün olay filtresinden önce yakalar;
bu yüzden testler işlevleri doğrudan çağırmak yerine gerçek fare ve tuş olayı gönderir.
"""

import os
import sys
import unittest

import pymupdf as fitz
from PyQt6.QtCore import QEvent, QPointF, Qt
from PyQt6.QtGui import QColor, QMouseEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLineEdit

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.viewer import AuraPDFViewer

LINE = "Kopyalanacak belge metni"
OLD = "onceki pano"


class TextSelectionCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.app.setQuitOnLastWindowClosed(False)
        # Ana pencere kurmak pahalıdır; testler pencereyi paylaşır, her test yeni belge açar
        cls.viewer = AuraPDFViewer()
        cls.viewer.resize(1200, 900)
        cls.viewer.show()
        cls.viewer.activateWindow()

    @classmethod
    def tearDownClass(cls):
        cls.viewer.close()

    def setUp(self):
        self.viewer.set_tool_state("select")
        self.viewer.search_bar.hide()
        self.viewer._clipboard_item_data = None
        self.viewer.new_blank_document("blank")
        self.tab = self.viewer.get_current_tab_doc()
        self.tab.doc[0].insert_text(fitz.Point(72, 200), LINE, fontsize=14)
        self.tab.render_all_pages()
        self.app.processEvents()
        self.app.clipboard().setText(OLD)

    def tearDown(self):
        self.tab.is_modified = False
        self.viewer.close_tab(self.viewer.tab_widget.indexOf(self.tab))

    def _mouse(self, kind, pos, button, buttons):
        viewport = self.tab.view.viewport()
        event = QMouseEvent(kind, QPointF(pos), QPointF(viewport.mapToGlobal(pos)),
                            button, buttons, Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(viewport, event)

    def _drag_over_line(self):
        words = self.tab.doc[0].get_text("words")
        info, scale = self.tab.page_positions[0], self.tab.base_render_dpi

        def to_scene(word):
            return QPointF((word[0] + word[2]) / 2 * scale + info["left"],
                           (word[1] + word[3]) / 2 * scale + info["top"])

        first, last = to_scene(words[0]), to_scene(words[-1])
        self.tab.view.centerOn(first)
        self.app.processEvents()
        start, end = self.tab.view.mapFromScene(first), self.tab.view.mapFromScene(last)
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        # QTest basışı Qt'nin odak kurallarını da işletir (sendEvent işletmez)
        QTest.mousePress(self.tab.view.viewport(), left, pos=start)
        self._mouse(QEvent.Type.MouseMove, end, none, left)
        self._mouse(QEvent.Type.MouseButtonRelease, end, left, none)
        self.app.processEvents()
        self.assertEqual(self.tab.selected_text, LINE)

    def _press_copy(self):
        target = self.app.focusWidget() or self.tab.view.viewport()
        QTest.keyClick(target, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()

    def _add_text_box(self):
        record = {"type": "text", "page": 0, "x": 60.0, "y": 420.0, "w": 180.0, "h": 50.0,
                  "text": "Eski metin kutusu", "font_size": 14, "color": QColor(0, 0, 0)}
        self.tab.drawings.append(record)
        self.tab.render_text_item(record)
        self.tab.last_text_item = record["item_ref"]
        return record["item_ref"]

    def test_ctrl_c_copies_selected_pdf_text(self):
        self._drag_over_line()
        self._press_copy()
        self.assertEqual(self.app.clipboard().text(), LINE)

    def test_selected_pdf_text_wins_over_last_text_box(self):
        self._add_text_box()
        self._drag_over_line()
        self._press_copy()
        self.assertEqual(self.app.clipboard().text(), LINE)

    def test_ctrl_c_copies_pdf_text_after_typing_in_search_box(self):
        self.viewer.toggle_search_bar()
        self.app.processEvents()
        self.assertIsInstance(self.app.focusWidget(), QLineEdit)
        QTest.keyClicks(self.app.focusWidget(), "belge")
        self._drag_over_line()
        self._press_copy()
        self.assertEqual(self.app.clipboard().text(), LINE)

    def test_ctrl_c_still_copies_selected_item(self):
        item = self._add_text_box()
        item.setSelected(True)
        self._press_copy()
        self.assertEqual(self.tab._clipboard_item_data["text"], "Eski metin kutusu")

    def test_item_selected_with_another_tool_wins_over_old_text_selection(self):
        item = self._add_text_box()
        self._drag_over_line()
        self.viewer.set_tool_state("selection_tool")
        item.setSelected(True)
        self._press_copy()
        self.assertEqual(self.tab._clipboard_item_data["text"], "Eski metin kutusu")

    def test_ctrl_c_without_selection_keeps_clipboard(self):
        self._press_copy()
        self.assertEqual(self.app.clipboard().text(), OLD)


if __name__ == "__main__":
    unittest.main()
