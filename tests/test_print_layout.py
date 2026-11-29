"""
AuraPDF - Yazdırma yerleşim motoru testleri
===========================================
Fiziksel yazıcı yolu her yaprakta yalnızca ilk sayfayı çiziyordu (N-up ve kitapçık sayfa kaybediyordu),
poster ve özel ölçek yok sayılıyordu. Yerleşim artık `src/core/print_layout.py` içinde; bu testler
her düzen modunun yaprak sayısını ve sayfa yerleşimini, ardından arka plan yazdırma işini
(PDF çıkışlı QPrinter ile) doğrular.
"""
import os
import sys
import tempfile
import unittest

import pymupdf as fitz

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.print_layout import (  # noqa: E402
    PrintLayoutOptions, compute_sheets, build_imposed_pdf, page_sizes_of, booklet_sides,
    FIT_MARGIN, POSTER_MARGIN,
)

LETTER = (612.0, 792.0)


def make_doc(n, size=LETTER):
    doc = fitz.open()
    for i in range(n):
        page = doc.new_page(width=size[0], height=size[1])
        page.insert_text(fitz.Point(size[0] / 2 - 20, size[1] / 2), f"P{i}", fontsize=24)
    return doc


def word_center(page, text):
    for w in page.get_text("words"):
        if w[4] == text:
            return ((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)
    return None


def inside(pt, rect, tol=0.5):
    x, y = pt
    return rect[0] - tol <= x <= rect[2] + tol and rect[1] - tol <= y <= rect[3] + tol


class SingleSizeLayoutTests(unittest.TestCase):
    def setUp(self):
        self.doc = make_doc(5)
        self.sizes = page_sizes_of(self.doc)

    def test_fit_one_sheet_per_page_inside_margins(self):
        sheets = compute_sheets(self.sizes, [0, 1, 2, 3, 4], PrintLayoutOptions(paper=(595.28, 841.89)))
        self.assertEqual(len(sheets), 5)
        for i, sh in enumerate(sheets):
            self.assertEqual(sh.pages(), [i])
            x0, y0, x1, y1 = sh.placements[0].rect
            self.assertGreaterEqual(x0, FIT_MARGIN - 1e-6)
            self.assertLessEqual(x1, sh.width - FIT_MARGIN + 1e-6)
            self.assertAlmostEqual((x1 - x0) / (y1 - y0), 612 / 792, places=4)

    def test_custom_scale_is_applied_and_centered(self):
        opts = PrintLayoutOptions(paper=LETTER, sizing="custom", custom_scale=50)
        sheets = compute_sheets(self.sizes, [2], opts)
        x0, y0, x1, y1 = sheets[0].placements[0].rect
        self.assertAlmostEqual(x1 - x0, 306.0)
        self.assertAlmostEqual(y1 - y0, 396.0)
        self.assertAlmostEqual(x0, 153.0)
        self.assertAlmostEqual(y0, 198.0)

    def test_actual_and_shrink(self):
        small = [(300.0, 400.0), (1000.0, 1400.0)]
        actual = compute_sheets(small, [0], PrintLayoutOptions(paper=LETTER, sizing="actual"))
        r = actual[0].placements[0].rect
        self.assertAlmostEqual(r[2] - r[0], 300.0)
        shrink = compute_sheets(small, [0, 1], PrintLayoutOptions(paper=LETTER, sizing="shrink"))
        r0, r1 = shrink[0].placements[0].rect, shrink[1].placements[0].rect
        self.assertAlmostEqual(r0[2] - r0[0], 300.0)            # küçük sayfa 1:1
        self.assertLessEqual(r1[3] - r1[1], 792 - 2 * FIT_MARGIN + 1e-6)  # büyük sayfa küçültülür

    def test_imposed_pdf_matches_sheets(self):
        opts = PrintLayoutOptions(paper=LETTER, sizing="custom", custom_scale=50)
        sheets = compute_sheets(self.sizes, [4, 1], opts)
        out = build_imposed_pdf(self.doc, sheets)
        self.assertEqual(len(out), 2)
        self.assertTrue(inside(word_center(out[0], "P4"), sheets[0].placements[0].rect))
        self.assertTrue(inside(word_center(out[1], "P1"), sheets[1].placements[0].rect))


class MultipleLayoutTests(unittest.TestCase):
    def test_no_page_is_dropped(self):
        doc = make_doc(10)
        sizes = page_sizes_of(doc)
        for n, expected in ((2, 5), (4, 3), (6, 2), (9, 2), (16, 1)):
            sheets = compute_sheets(sizes, list(range(10)), PrintLayoutOptions(mode="multiple", pages_per_sheet=n))
            self.assertEqual(len(sheets), expected, n)
            self.assertEqual([p for sh in sheets for p in sh.pages()], list(range(10)), n)
            out = build_imposed_pdf(doc, sheets)
            self.assertEqual(len(out), expected)
            for sh_idx, sh in enumerate(sheets):
                for pl in sh.placements:
                    c = word_center(out[sh_idx], f"P{pl.page}")
                    self.assertIsNotNone(c, (n, pl.page))
                    self.assertTrue(inside(c, pl.rect), (n, pl.page))

    def test_page_order(self):
        sizes = page_sizes_of(make_doc(4))
        def centers(order):
            sh = compute_sheets(sizes, [0, 1, 2, 3], PrintLayoutOptions(
                mode="multiple", pages_per_sheet=4, page_order=order))[0]
            return [((pl.rect[0] + pl.rect[2]) / 2, (pl.rect[1] + pl.rect[3]) / 2) for pl in sh.placements]
        h = centers("horiz")
        self.assertLess(h[0][0], h[1][0]); self.assertAlmostEqual(h[0][1], h[1][1]); self.assertLess(h[0][1], h[2][1])
        hr = centers("horiz_rev")
        self.assertGreater(hr[0][0], hr[1][0]); self.assertAlmostEqual(hr[0][1], hr[1][1])
        v = centers("vert")
        self.assertAlmostEqual(v[0][0], v[1][0]); self.assertLess(v[0][1], v[1][1]); self.assertLess(v[0][0], v[2][0])
        vr = centers("vert_rev")
        self.assertGreater(vr[0][0], vr[2][0])

    def test_two_up_is_landscape_and_borders(self):
        sizes = page_sizes_of(make_doc(2))
        sh = compute_sheets(sizes, [0, 1], PrintLayoutOptions(mode="multiple", pages_per_sheet=2, page_border=True))[0]
        self.assertGreater(sh.width, sh.height)
        self.assertEqual(len(sh.borders), 2)


class BookletLayoutTests(unittest.TestCase):
    def test_saddle_stitch_order_with_blanks(self):
        self.assertEqual(booklet_sides(list(range(6))),
                         [(None, 0), (1, None), (5, 2), (3, 4)])
        self.assertEqual(booklet_sides(list(range(8))),
                         [(7, 0), (1, 6), (5, 2), (3, 4)])

    def test_sheet_count_and_placement(self):
        doc = make_doc(8)
        sizes = page_sizes_of(doc)
        sheets = compute_sheets(sizes, list(range(8)), PrintLayoutOptions(mode="booklet", paper=LETTER))
        self.assertEqual(len(sheets), 4)
        self.assertEqual([sh.pages() for sh in sheets], [[7, 0], [1, 6], [5, 2], [3, 4]])
        self.assertGreater(sheets[0].width, sheets[0].height)
        out = build_imposed_pdf(doc, sheets)
        self.assertEqual(len(out), 4)
        left, right = word_center(out[0], "P7"), word_center(out[0], "P0")
        self.assertLess(left[0], sheets[0].width / 2)
        self.assertGreater(right[0], sheets[0].width / 2)

    def test_subset_and_right_binding(self):
        sizes = page_sizes_of(make_doc(8))
        fronts = compute_sheets(sizes, list(range(8)), PrintLayoutOptions(mode="booklet", booklet_subset="front"))
        self.assertEqual([sh.pages() for sh in fronts], [[7, 0], [5, 2]])
        backs = compute_sheets(sizes, list(range(8)), PrintLayoutOptions(mode="booklet", booklet_subset="back"))
        self.assertEqual([sh.pages() for sh in backs], [[1, 6], [3, 4]])
        rtl = compute_sheets(sizes, list(range(8)), PrintLayoutOptions(mode="booklet", booklet_binding="right"))
        self.assertEqual(rtl[0].pages(), [0, 7])

    def test_tall_binding_stacks_rotated_pages(self):
        doc = make_doc(4)
        sheets = compute_sheets(page_sizes_of(doc), list(range(4)),
                                PrintLayoutOptions(mode="booklet", paper=LETTER, booklet_binding="left_tall"))
        self.assertEqual(len(sheets), 2)
        sh = sheets[0]
        self.assertLess(sh.width, sh.height)
        top, bottom = sh.placements
        self.assertLess(top.rect[3], sh.height / 2 + 1e-6)
        self.assertGreater(bottom.rect[1], sh.height / 2 - 1e-6)
        self.assertGreater(top.rect[2] - top.rect[0], top.rect[3] - top.rect[1])  # döndürülmüş: yatay
        out = build_imposed_pdf(doc, sheets)
        self.assertLess(word_center(out[0], "P3")[1], sh.height / 2)
        self.assertGreater(word_center(out[0], "P0")[1], sh.height / 2)


class PosterLayoutTests(unittest.TestCase):
    def test_tiles_cover_enlarged_page(self):
        doc = make_doc(2)
        sizes = page_sizes_of(doc)
        opts = PrintLayoutOptions(mode="poster", paper=LETTER, poster_scale=200,
                                  poster_cut_marks=True, poster_labels=True)
        sheets = compute_sheets(sizes, [1], opts)
        tile_w, tile_h = 612 - 2 * POSTER_MARGIN, 792 - 2 * POSTER_MARGIN
        import math
        expected = math.ceil(1224 / tile_w) * math.ceil(1584 / tile_h)
        self.assertEqual(len(sheets), expected)
        area = sum((pl.clip[2] - pl.clip[0]) * (pl.clip[3] - pl.clip[1]) for sh in sheets for pl in sh.placements)
        self.assertAlmostEqual(area, 612 * 792, places=3)  # parçalar sayfayı örtüşmesiz tam kaplar
        for sh in sheets:
            pl = sh.placements[0]
            self.assertEqual(pl.page, 1)
            self.assertAlmostEqual((pl.rect[2] - pl.rect[0]), (pl.clip[2] - pl.clip[0]) * 2)
            self.assertEqual(len(sh.cut_marks), 8)
            self.assertTrue(sh.label.startswith("2: "))
        out = build_imposed_pdf(doc, sheets)
        self.assertEqual(len(out), expected)

    def test_overlap_adds_tiles_and_small_scale_is_one_sheet(self):
        sizes = page_sizes_of(make_doc(1))
        no_overlap = compute_sheets(sizes, [0], PrintLayoutOptions(mode="poster", paper=LETTER, poster_scale=180))
        overlap = compute_sheets(sizes, [0], PrintLayoutOptions(mode="poster", paper=LETTER, poster_scale=180,
                                                                poster_overlap=50))
        self.assertGreaterEqual(len(overlap), len(no_overlap))
        c0, c1 = overlap[0].placements[0].clip, overlap[1].placements[0].clip
        self.assertAlmostEqual(c0[2] - c1[0], 50 / 1.8, places=3)
        one = compute_sheets(sizes, [0], PrintLayoutOptions(mode="poster", paper=LETTER, poster_scale=50))
        self.assertEqual(len(one), 1)


class PrintJobWorkerTests(unittest.TestCase):
    """Arka plan yazdırma işi: PDF çıkışlı QPrinter ile gerçek yazıcı olmadan sayfa sayısı doğrulanır."""

    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def _run(self, doc, pages, sheets, direct):
        from PyQt6.QtPrintSupport import QPrinter
        from src.ui.dialogs.print_dialog import PrintJobWorker
        out = os.path.join(tempfile.mkdtemp(prefix="aurapdf_print_"), "out.pdf")
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(out)
        if not direct:
            printer.setFullPage(True)
        worker = PrintJobWorker(printer, doc.tobytes(), pages, sheets, direct, False, 72)
        seen = []
        worker.progress.connect(lambda c, t: seen.append((c, t)))
        worker.start()
        self.assertTrue(worker.wait(30000))
        self.app.processEvents()
        self.assertEqual(worker.status, "done", worker.error)
        with fitz.open(out) as res:
            return len(res), seen

    def test_direct_single_page_path(self):
        doc = make_doc(3)
        count, seen = self._run(doc, [0, 1, 2], [], True)
        self.assertEqual(count, 3)
        self.assertEqual(seen[-1], (3, 3))

    def test_nup_path_prints_every_sheet(self):
        doc = make_doc(5)
        sheets = compute_sheets(page_sizes_of(doc), list(range(5)),
                                PrintLayoutOptions(mode="multiple", pages_per_sheet=4))
        count, _ = self._run(doc, list(range(5)), sheets, False)
        self.assertEqual(count, 2)


class PrintDialogIntegrationTests(unittest.TestCase):
    """Diyalog: kitapçık önizlemesi yazdırma sırasını izler, yerel panel ayarları korunur."""

    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def _dialog(self, n=8):
        from src.ui.dialogs.print_dialog import AuraPrintDialog

        class TabDoc:
            pass
        td = TabDoc()
        td.doc = make_doc(n)
        td.file_path = "x.pdf"
        td.current_page_idx = 0
        return AuraPrintDialog(td, None)

    def test_booklet_preview_matches_imposition(self):
        dlg = self._dialog(6)
        dlg.sizing_tabs.set_current_index(3)
        self.assertEqual(dlg._layout_options().mode, "booklet")
        self.assertEqual(dlg._calculate_sheets(list(range(6))), [[-1, 0], [1, -1], [5, 2], [3, 4]])
        dlg.deleteLater()

    def test_native_panel_settings_are_kept(self):
        from unittest import mock
        from PyQt6.QtGui import QPageLayout, QPageSize
        from PyQt6.QtPrintSupport import QPrinter
        from PyQt6.QtWidgets import QDialog
        from src.ui.dialogs import print_dialog as pd

        dlg = self._dialog(3)
        dlg.cmb_printer.addItem("Test Printer", "Test Printer")
        dlg.cmb_printer.setCurrentIndex(dlg.cmb_printer.findData("Test Printer"))

        class FakePanel:
            def __init__(self, printer, parent):
                self.printer = printer
            def setOption(self, *a):
                pass
            def exec(self):
                self.printer.setCopyCount(3)
                self.printer.setPageSize(QPageSize(QPageSize.PageSizeId.A3))
                self.printer.setPageOrientation(QPageLayout.Orientation.Landscape)
                self.printer.setColorMode(QPrinter.ColorMode.GrayScale)
                return QDialog.DialogCode.Accepted

        with mock.patch.object(pd, "QPrintDialog", FakePanel):
            dlg._open_printer_properties()
        kept = dlg._native_printer
        self.assertIsNotNone(kept)
        self.assertEqual(dlg.spn_copies.value(), 3)
        self.assertEqual(dlg.cmb_paper.currentData(), "a3")
        self.assertTrue(dlg.rb_orient_land.isChecked())
        self.assertTrue(dlg.chk_grayscale.isChecked())

        started = []
        with mock.patch.object(pd.PrintJobWorker, "start", lambda self: started.append(self)):
            dlg._execute_physical_print([0, 1, 2], "Test Printer")
        self.assertEqual(len(started), 1)
        self.assertIs(started[0]._printer, kept)
        self.assertEqual(kept.copyCount(), 3)
        self.assertTrue(started[0]._direct)
        dlg._print_worker = None

        # Başka yazıcı seçilince eski panel ayarları bırakılır
        dlg.cmb_printer.setCurrentIndex(dlg.cmb_printer.findData("save_pdf"))
        self.assertIsNone(dlg._native_printer)
        dlg.deleteLater()


if __name__ == "__main__":
    unittest.main()
