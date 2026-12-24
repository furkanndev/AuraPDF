"""Dijital imzalı PDF'in üzerine kaydetmek imzayı bozar; kullanıcı uyarılmadan yapılmamalı."""

import os
import sys
import tempfile
import unittest
from unittest import mock

import pymupdf as fitz
from PyQt6.QtWidgets import QApplication

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.pdf_signatures import has_digital_signature


def make_signature_pdf(signed=True):
    """İmza alanı olan bir PDF üretir; signed=False ise alan boştur (imza değeri yok)."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "sozlesme")
    field = doc.get_new_xref()
    value = ""
    if signed:
        sig = doc.get_new_xref()
        doc.update_object(sig, "<</Type/Sig/Filter/Adobe.PPKLite/SubFilter/ETSI.CAdES.detached"
                               "/ByteRange[0 10 20 10]/Contents<00>>>")
        value = f"/V {sig} 0 R"
    doc.update_object(field, f"<</Type/Annot/Subtype/Widget/FT/Sig/T(Imza1)/Rect[72 600 200 650]/P {page.xref} 0 R{value}>>")
    doc.xref_set_key(page.xref, "Annots", f"[{field} 0 R]")
    doc.xref_set_key(doc.pdf_catalog(), "AcroForm", f"<</Fields[{field} 0 R]/SigFlags {3 if signed else 1}>>")
    return doc.tobytes()


class SignatureDetectionTests(unittest.TestCase):
    def test_signed_document_is_detected(self):
        self.assertTrue(has_digital_signature(fitz.open("pdf", make_signature_pdf(True))))

    def test_empty_signature_field_is_not_a_signature(self):
        self.assertFalse(has_digital_signature(fitz.open("pdf", make_signature_pdf(False))))

    def test_plain_document_is_not_signed(self):
        doc = fitz.open()
        doc.new_page()
        self.assertFalse(has_digital_signature(doc))
        self.assertFalse(has_digital_signature(None))


class SignedSaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.app.setQuitOnLastWindowClosed(False)
        from src.viewer import AuraPDFViewer
        # Son dosyalar listesi (AuraPDF/History) conftest tarafından yalıtılmaz; gerçek listeye yazılmasın
        recent = mock.patch.object(AuraPDFViewer, "add_to_recent_files")
        recent.start()
        cls.addClassCleanup(recent.stop)
        cls.viewer = AuraPDFViewer()

    @classmethod
    def tearDownClass(cls):
        # close() kullanıcının gerçek oturum kaydını (AuraPDF/Session) değiştirir; pencere yalnızca bırakılır
        cls.viewer.deleteLater()

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "imzali.pdf")
        self.original = make_signature_pdf(True)
        self._open(self.original)

    def tearDown(self):
        self.viewer.close_tab(self.viewer.tab_widget.currentIndex())
        self.folder.cleanup()

    def _open(self, data):
        with open(self.path, "wb") as f:
            f.write(data)
        self.viewer.add_pdf_tab(self.path)
        self.tab = self.viewer.get_current_tab_doc()

    def _disk(self):
        with open(self.path, "rb") as f:
            return f.read()

    def _answer(self, choice):
        return mock.patch.object(self.viewer, "_ask_signed_overwrite", return_value=choice)

    def test_cancel_leaves_the_signed_file_untouched(self):
        with self._answer("cancel") as ask:
            self.viewer.save_pdf()
        ask.assert_called_once()
        self.assertEqual(self._disk(), self.original)

    def test_overwrite_saves_and_asks_only_once(self):
        with self._answer("overwrite") as ask:
            self.viewer.save_pdf()
            self.viewer.save_pdf()
        ask.assert_called_once()
        self.assertNotEqual(self._disk(), self.original)

    def test_file_signed_again_outside_the_app_asks_again(self):
        with self._answer("overwrite"):
            self.viewer.save_pdf()
        with open(self.path, "wb") as f:
            f.write(self.original)
        self.tab.reload_from_disk()
        with self._answer("cancel") as ask:
            self.viewer.save_pdf()
        ask.assert_called_once()
        self.assertEqual(self._disk(), self.original)

    def test_copy_goes_to_a_new_file_and_keeps_the_original(self):
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        target = os.path.join(self.folder.name, "yeni.pdf")
        with self._answer("copy") as ask, mock.patch.object(QMessageBox, "information"), \
                mock.patch.object(QFileDialog, "getSaveFileName", return_value=(target, "")) as pick:
            self.viewer.save_pdf()
        ask.assert_called_once()
        self.assertEqual(self._disk(), self.original)
        self.assertTrue(os.path.isfile(target))
        # Önerilen ad imzalı dosyanın kendisi olmamalı
        self.assertNotEqual(os.path.abspath(pick.call_args.args[2]), os.path.abspath(self.path))

    def test_save_as_over_the_signed_file_also_asks(self):
        from PyQt6.QtWidgets import QFileDialog
        with self._answer("cancel") as ask, \
                mock.patch.object(QFileDialog, "getSaveFileName", return_value=(self.path, "")):
            self.viewer.save_as_pdf()
        ask.assert_called_once()
        self.assertEqual(self._disk(), self.original)

    def test_unsigned_file_saves_without_question(self):
        self.viewer.close_tab(self.viewer.tab_widget.currentIndex())
        doc = fitz.open()
        doc.new_page()
        self._open(doc.tobytes())
        with self._answer("cancel") as ask:
            self.viewer.save_pdf()
        ask.assert_not_called()


if __name__ == "__main__":
    unittest.main()
