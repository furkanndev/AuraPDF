"""Kalıcı karartma: yalnızca istenen alan silinmeli, istenen her alan silinmeli."""

import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import pymupdf as fitz
from PyQt6.QtCore import QEvent, QPointF, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication, QMessageBox

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.ui.dialogs import pdf_redaction_dialog as rd

_app = QApplication.instance() or QApplication(sys.argv)


def _doc(*page_texts, width=595, height=842):
    doc = fitz.open()
    for text in page_texts:
        doc.new_page(width=width, height=height).insert_text((100, 100), text, fontsize=14)
    return doc


def _dialog(doc, file_path="", **tab_attrs):
    tab = SimpleNamespace(doc=doc, file_path=file_path, current_page_idx=0, **tab_attrs)
    dlg = rd.PDFRedactionDialog(SimpleNamespace(get_current_tab_doc=lambda: tab))
    dlg.detected_items.clear()
    dlg.show()  # önizleme etiketi gerçek boyutunu yerleşimden alır
    return dlg


def _drag(label, x0, y0, x1, y1):
    """Önizleme etiketinin kendi koordinatlarında fareyle kutu çizer."""
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    for kind, x, y in ((QEvent.Type.MouseButtonPress, x0, y0), (QEvent.Type.MouseMove, x1, y1),
                       (QEvent.Type.MouseButtonRelease, x1, y1)):
        event = QMouseEvent(kind, QPointF(x, y), QPointF(x, y), left, left, none)
        {QEvent.Type.MouseButtonPress: label.mousePressEvent, QEvent.Type.MouseMove: label.mouseMoveEvent,
         QEvent.Type.MouseButtonRelease: label.mouseReleaseEvent}[kind](event)


def _draw_over(dlg, seen_rect):
    """Sayfada görünen dikdörtgenin üzerine, pixmap'in ekrandaki gerçek yerine göre kutu çizer."""
    _app.processEvents()
    label = dlg.preview_label
    pix = label.pixmap()
    dx = (label.width() - pix.width()) // 2
    dy = (label.height() - pix.height()) // 2
    assert dx >= 0 and dy >= 0, "önizleme etiketi yerleşmedi"
    zoom = pix.width() / dlg.doc[dlg.current_page].rect.width
    r = fitz.Rect(seen_rect) + (-4, -4, 4, 4)
    _drag(label, dx + r.x0 * zoom, dy + r.y0 * zoom, dx + r.x1 * zoom, dy + r.y1 * zoom)


class RedactionAreaTests(unittest.TestCase):
    def test_small_box_on_scanned_page_keeps_the_rest_of_the_scan(self):
        source = fitz.open()
        page = source.new_page(width=400, height=400)
        for y in range(40, 380, 20):
            page.insert_text((30, y), "TARANMIS SAYFA METNI " * 2, fontsize=11)
        scan = fitz.open()
        target = scan.new_page(width=400, height=400)
        target.insert_image(target.rect, pixmap=page.get_pixmap(dpi=100, alpha=False))
        lower = fitz.Rect(0, 200, 400, 400)
        before = scan[0].get_pixmap(clip=lower).samples

        dlg = _dialog(scan)
        dlg.cmb_overlay_text.setCurrentText("")
        _draw_over(dlg, fitz.Rect(30, 28, 90, 44))
        dlg._execute_redactions_on_doc(scan)

        out = fitz.open("pdf", scan.tobytes(garbage=4))
        self.assertEqual(out[0].get_pixmap(clip=lower).samples, before)
        # Karartılan pikseller dosyadaki görüntünün içinden de silinmiş olmalı
        images = [x for x in range(1, out.xref_length()) if out.xref_is_image(x)]
        self.assertEqual(len(images), 1)
        stored = fitz.Pixmap(fitz.csGRAY, fitz.Pixmap(out, images[0]))
        k = stored.width / 400
        area = [stored.pixel(int(x * k), int(y * k))[0] for x in range(32, 88) for y in range(30, 43)]
        self.assertEqual(len(set(area)), 1)

    def test_pixels_are_removed_from_jpeg_scans(self):
        source = fitz.open()
        page = source.new_page(width=400, height=400)
        for y in range(40, 380, 20):
            page.insert_text((30, y), "TARANMIS SAYFA METNI " * 2, fontsize=11)
        scan = fitz.open()
        target = scan.new_page(width=400, height=400)
        target.insert_image(target.rect, stream=page.get_pixmap(dpi=100, alpha=False).tobytes("jpeg"))
        dlg = _dialog(scan)
        dlg.cmb_overlay_text.setCurrentText("")
        _draw_over(dlg, fitz.Rect(30, 28, 90, 44))
        dlg._execute_redactions_on_doc(scan)
        out = fitz.open("pdf", scan.tobytes(garbage=4))
        stored = fitz.Pixmap(fitz.csGRAY, fitz.Pixmap(out, out[0].get_images()[0][0]))
        k = stored.width / 400
        area = [stored.pixel(int(x * k), int(y * k))[0] for x in range(34, 86) for y in range(32, 41)]
        self.assertLess(max(area) - min(area), 40)

    def test_boxes_drawn_on_each_page_are_kept_and_applied(self):
        doc = _doc("BIRINCI", "IKINCI", "UCUNCU")
        dlg = _dialog(doc)
        _draw_over(dlg, doc[0].search_for("BIRINCI")[0])
        dlg._next_page()
        self.assertEqual(dlg.preview_label.manual_rects, [])
        _draw_over(dlg, doc[1].search_for("IKINCI")[0])
        dlg._next_page()
        dlg._prev_page()
        self.assertEqual(len(dlg.preview_label.manual_rects), 1)

        dlg._execute_redactions_on_doc(doc)
        self.assertNotIn("BIRINCI", doc[0].get_text())
        self.assertNotIn("IKINCI", doc[1].get_text())
        self.assertIn("UCUNCU", doc[2].get_text())

    def test_clear_button_only_clears_the_visible_page(self):
        doc = _doc("BIRINCI", "IKINCI")
        dlg = _dialog(doc)
        _draw_over(dlg, doc[0].search_for("BIRINCI")[0])
        dlg._next_page()
        _draw_over(dlg, doc[1].search_for("IKINCI")[0])
        dlg._clear_manual_rects()
        dlg._execute_redactions_on_doc(doc)
        self.assertNotIn("BIRINCI", doc[0].get_text())
        self.assertIn("IKINCI", doc[1].get_text())

    def test_box_on_rotated_page_removes_the_text_under_it(self):
        for rotation in (90, 180, 270):
            with self.subTest(rotation=rotation):
                doc = _doc("GIZLIMETIN", width=400, height=600)
                doc[0].insert_text((100, 400), "KALACAK", fontsize=14)
                doc[0].set_rotation(rotation)
                dlg = _dialog(doc)
                _draw_over(dlg, doc[0].search_for("GIZLIMETIN")[0] * doc[0].rotation_matrix)
                dlg._execute_redactions_on_doc(doc)
                self.assertNotIn("GIZLIMETIN", doc[0].get_text())
                self.assertIn("KALACAK", doc[0].get_text())

    def test_box_is_applied_where_it_is_drawn_when_preview_is_wider_than_page(self):
        doc = _doc("GIZLIMETIN")
        dlg = _dialog(doc)
        dlg.resize(2600, 1700)
        _app.processEvents()
        self.assertGreater(dlg.preview_label.width(), dlg.preview_label.pixmap().width() + 100)
        _draw_over(dlg, doc[0].search_for("GIZLIMETIN")[0])
        dlg._execute_redactions_on_doc(doc)
        self.assertNotIn("GIZLIMETIN", doc[0].get_text())


class RedactionCleanupTests(unittest.TestCase):
    def test_metadata_cleaning_removes_xmp_and_custom_fields(self):
        doc = _doc("metin")
        doc.set_metadata({"author": "ORNEK YAZAR"})
        info = int(doc.xref_get_key(-1, "Info")[1].split()[0])
        doc.xref_set_key(info, "Company", "(ORNEK SIRKET)")
        doc.set_xml_metadata('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf>ORNEK YAZAR</rdf></x:xmpmeta>')
        dlg = _dialog(doc)
        dlg._execute_redactions_on_doc(doc)
        raw = doc.tobytes(garbage=4, expand=255)
        self.assertNotIn(b"ORNEK YAZAR", raw)
        self.assertNotIn(b"ORNEK SIRKET", raw)

    def test_metadata_is_kept_when_cleaning_is_off(self):
        doc = _doc("metin")
        doc.set_metadata({"author": "ORNEK YAZAR"})
        dlg = _dialog(doc)
        dlg.chk_clean_meta.setChecked(False)
        dlg._execute_redactions_on_doc(doc)
        self.assertEqual(doc.metadata["author"], "ORNEK YAZAR")

    def test_web_links_are_removed_only_when_asked(self):
        for wanted in (True, False):
            with self.subTest(wanted=wanted):
                doc = _doc("bir", "iki")
                doc[0].insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(10, 10, 60, 30), "uri": "https://example.com"})
                doc[0].insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(10, 40, 60, 60), "uri": "mailto:a@example.com"})
                doc[0].insert_link({"kind": fitz.LINK_GOTO, "from": fitz.Rect(10, 70, 60, 90), "page": 1})
                dlg = _dialog(doc)
                dlg.chk_clean_links.setChecked(wanted)
                dlg._execute_redactions_on_doc(doc)
                kinds = sorted(link["kind"] for link in doc[0].get_links())
                expected = [fitz.LINK_GOTO] if wanted else sorted([fitz.LINK_GOTO, fitz.LINK_URI, fitz.LINK_URI])
                self.assertEqual(kinds, expected)

    def test_redacted_copy_is_made_from_the_document_on_screen(self):
        """Kaydedilmemiş sayfa sırası değişmişse kopyada yanlış sayfa karartılmamalı."""
        with tempfile.TemporaryDirectory() as folder:
            original = os.path.join(folder, "asil.pdf")
            _doc("GIZLIMETIN", "ACIKMETIN").save(original)
            with open(original, "rb") as f:
                doc = fitz.open("pdf", f.read())
            doc.move_page(0, -1)  # diske kaydedilmedi: GIZLIMETIN artık 2. sayfada
            exported = []
            dlg = _dialog(doc, original, export_drawings_to_pdf=lambda target: exported.append(target))
            dlg._next_page()
            _draw_over(dlg, doc[1].search_for("GIZLIMETIN")[0])
            target = os.path.join(folder, "kopya.pdf")
            with mock.patch.object(rd.QFileDialog, "getSaveFileName", return_value=(target, "")), \
                    mock.patch.object(QMessageBox, "information"), \
                    mock.patch.object(QMessageBox, "critical", side_effect=AssertionError):
                dlg._apply_redactions_save_as()
            with fitz.open(target) as copy:
                text = "".join(page.get_text() for page in copy)
            self.assertNotIn("GIZLIMETIN", text)
            self.assertIn("ACIKMETIN", text)
            self.assertEqual(len(exported), 1)
            self.assertIn("GIZLIMETIN", doc[1].get_text())  # ekrandaki belge değişmez


if __name__ == "__main__":
    unittest.main()
