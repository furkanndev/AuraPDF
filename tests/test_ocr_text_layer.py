"""Aranabilir PDF (OCR) metin katmanı: tanınan her satır, doğru yerde ve görünmez olarak yazılmalı."""

import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

import pymupdf as fitz
from PyQt6.QtWidgets import QApplication

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.i18n import LanguageManager
from src.core.ocr_layer import add_invisible_text


def _reopen(doc):
    return fitz.open("pdf", doc.tobytes(garbage=4, deflate=True))


def _overlap(a, b):
    """İki dikdörtgenin kesişiminin küçük olana oranı."""
    inter = fitz.Rect(a) & fitz.Rect(b)
    if inter.is_empty:
        return 0.0
    return inter.get_area() / min(fitz.Rect(a).get_area(), fitz.Rect(b).get_area())


class InvisibleTextLayerTests(unittest.TestCase):
    def test_lines_of_every_size_are_searchable_in_place(self):
        doc = fitz.open()
        page = doc.new_page()
        lines, y = [], 40
        for i, height in enumerate((9, 12, 14, 18, 24, 40, 60)):
            lines.append((fitz.Rect(50, y, 50 + height * 6, y + height), f"Satir{i} deneme"))
            y += height + 12
        self.assertEqual(add_invisible_text(page, lines), len(lines))

        out = _reopen(doc)[0]
        for rect, text in lines:
            hits = out.search_for(text)
            self.assertEqual(len(hits), 1, text)
            self.assertGreater(_overlap(hits[0], rect), 0.9, text)
            self.assertAlmostEqual(hits[0].width, rect.width, delta=2)

    def test_turkish_letters_survive(self):
        doc = fitz.open()
        page = doc.new_page()
        text = "Şirket yetkilisi Çağrı Güneş IĞDIR ıİöü"
        add_invisible_text(page, [(fitz.Rect(50, 100, 350, 114), text)])
        self.assertIn(text, _reopen(doc)[0].get_text())

    def test_layer_is_invisible_and_small(self):
        doc = fitz.open()
        page = doc.new_page()
        before = page.get_pixmap().samples
        add_invisible_text(page, [(fitz.Rect(50, 100, 350, 130), "Görünmez satır")])
        self.assertEqual(doc[0].get_pixmap().samples, before)
        self.assertLess(len(doc.tobytes(garbage=4, deflate=True)), 200_000)

    def test_rotated_pages_get_text_where_it_is_seen(self):
        for rotation in (90, 180, 270):
            with self.subTest(rotation=rotation):
                doc = fitz.open()
                page = doc.new_page(width=400, height=600)
                page.set_rotation(rotation)
                seen = fitz.Rect(60, 80, 260, 100)
                add_invisible_text(page, [(seen, "Donuk sayfa")])
                out = _reopen(doc)[0]
                hits = out.search_for("Donuk sayfa")
                self.assertEqual(len(hits), 1)
                self.assertGreater(_overlap(hits[0] * out.rotation_matrix, seen), 0.9)

    def test_existing_digital_text_is_not_duplicated(self):
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 100), "Zaten metin var", fontsize=14)
        rect = page.search_for("Zaten metin var")[0]
        written = add_invisible_text(page, [(rect, "Zaten metin var"), (fitz.Rect(50, 200, 200, 215), "Yeni satir")])
        self.assertEqual(written, 1)
        out = _reopen(doc)[0]
        self.assertEqual(len(out.search_for("Zaten metin var")), 1)
        self.assertEqual(len(out.search_for("Yeni satir")), 1)


@unittest.skipUnless(importlib.util.find_spec("rapidocr_onnxruntime"), "OCR motoru kurulu değil")
class OcrWorkerEndToEndTests(unittest.TestCase):
    def test_everything_the_engine_reads_ends_up_in_the_pdf(self):
        app = QApplication.instance() or QApplication(sys.argv)
        self.assertIsNotNone(app)
        from src.ui.dialogs.pdf_ocr_dialog import OCRWorker

        source = fitz.open()
        page = source.new_page()
        y = 70
        for size in (9, 11, 14, 24, 48):
            page.insert_text((40, y), f"Contract sample {size} pt", fontsize=size)
            y += size * 1.6 + 22
        scan = fitz.open()
        target = scan.new_page()
        target.insert_image(target.rect, pixmap=page.get_pixmap(dpi=200, alpha=False))

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "aranabilir.pdf")
            worker = OCRWorker(scan, [0], "sandwich", path)
            read, results = [], []
            worker.page_done.connect(lambda _i, _t, boxes: read.extend(text for _r, text in boxes))
            worker.finished_all.connect(lambda ok, message: results.append((ok, message)))
            worker.run()
            self.assertEqual([ok for ok, _ in results], [True])
            self.assertEqual(len(read), 5)
            with fitz.open(path) as out:
                text = out[0].get_text()
        for line in read:
            self.assertIn(line, text)

    def test_pages_that_fail_are_reported(self):
        app = QApplication.instance() or QApplication(sys.argv)
        self.assertIsNotNone(app)
        from src.ui.dialogs.pdf_ocr_dialog import OCRWorker

        class HalfBrokenEngine:
            calls = 0

            def __call__(self, _img):
                HalfBrokenEngine.calls += 1
                if HalfBrokenEngine.calls > 1:
                    raise RuntimeError("bozuk sayfa")
                return [[[[100, 100], [400, 100], [400, 130], [100, 130]], "Okunan satir", 0.9]], None

        doc = fitz.open()
        for _ in range(2):
            doc.new_page()
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch("src.ui.dialogs.pdf_ocr_dialog.create_ocr_engine", HalfBrokenEngine):
            for pages, expected_ok, failed in (([0, 1], True, "2"), ([1], False, "2")):
                results = []
                worker = OCRWorker(doc, pages, "sandwich", os.path.join(folder, f"{len(pages)}.pdf"))
                worker.finished_all.connect(lambda ok, message: results.append((ok, message)))
                worker.run()
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0][0], expected_ok)
                self.assertIn(LanguageManager.tr("ocr_failed_pages", pages=failed), results[0][1])


if __name__ == "__main__":
    unittest.main()
