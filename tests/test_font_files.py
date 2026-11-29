"""
AuraPDF - PDF'e yazılan metinler için font dosyaları
====================================================
macOS'ta font yolu boş dönünce PyMuPDF yerleşik "helv" fontuna düşüyor ve Türkçe karakterler
(Ş, ğ, ı, İ) kayboluyordu; doğrudan metin düzenleme ise eski metni silip yenisini yazamıyordu.
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fitz  # noqa: E402

from src.ui.direct_text_editor import get_unicode_font_path  # noqa: E402

mac_only = pytest.mark.skipif(sys.platform != "darwin", reason="macOS sistem fontları")
TURKISH = "Şığİöçü ŞİĞ"


@mac_only
@pytest.mark.parametrize("family,bold,italic,expected", [
    ("Arial", False, False, "Arial.ttf"),
    ("Arial", True, False, "Arial Bold.ttf"),
    ("Arial", False, True, "Arial Italic.ttf"),
    ("Arial", True, True, "Arial Bold Italic.ttf"),
    ("Times New Roman", False, False, "Times New Roman.ttf"),
    ("Verdana", True, False, "Verdana Bold.ttf"),
    ("Courier New", False, False, "Courier New.ttf"),
    ("helv", False, False, "Arial.ttf"),
])
def test_mac_known_families(family, bold, italic, expected):
    path = get_unicode_font_path(family, bold=bold, italic=italic)
    assert os.path.isfile(path)
    assert os.path.basename(path) == expected


@mac_only
@pytest.mark.parametrize("family", ["Calibri", "Segoe UI", "Consolas", "Aptos", "Bilinmeyen Font"])
def test_mac_windows_only_families_fall_back_to_existing_file(family):
    for bold in (False, True):
        path = get_unicode_font_path(family, bold=bold)
        assert path and os.path.isfile(path), (family, bold)


@mac_only
@pytest.mark.parametrize("family", ["Arial", "Calibri", "Segoe UI", "Bilinmeyen Font"])
def test_turkish_text_survives_pdf_roundtrip(family):
    fontfile = get_unicode_font_path(family)
    doc = fitz.open()
    page = doc.new_page()
    rc = page.insert_textbox(fitz.Rect(50, 50, 500, 200), TURKISH, fontname="f_test",
                             fontfile=fontfile, fontsize=14)
    assert rc >= 0
    assert page.get_text().strip().replace("\xa0", " ") == TURKISH


def test_windows_lookup_unchanged(monkeypatch, tmp_path):
    fonts = tmp_path / "Fonts"
    fonts.mkdir()
    (fonts / "arial.ttf").write_bytes(b"x")
    (fonts / "arialbd.ttf").write_bytes(b"x")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("WINDIR", str(tmp_path))
    assert get_unicode_font_path("Arial") == str(fonts / "arial.ttf")
    assert get_unicode_font_path("Arial", bold=True) == str(fonts / "arialbd.ttf")


@mac_only
def test_content_editor_font_on_mac():
    from src.ui.dialogs.pdf_content_editor_dialog import PDFContentEditorDialog
    path = PDFContentEditorDialog._get_unicode_font_path()
    assert path and os.path.isfile(path)


def test_direct_edit_failure_keeps_original_text(monkeypatch, tmp_path):
    # Yeni metin yazılamazsa (ör. font hatası) eski metin silinmiş halde kalmamalı
    from PyQt6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from src.viewer import AuraPDFViewer
    import src.ui.direct_text_editor as dte

    pdf = tmp_path / "edit.pdf"
    d = fitz.open()
    p = d.new_page()
    p.insert_text((72, 100), "Orijinal metin", fontsize=14)
    d.save(str(pdf))
    d.close()

    viewer = AuraPDFViewer()
    try:
        viewer.add_pdf_tab(str(pdf))
        tab = viewer.get_current_tab_doc()
        bbox = tab.doc[0].search_for("Orijinal metin")[0]

        def boom(*a, **k):
            raise RuntimeError("font failure")

        monkeypatch.setattr(dte, "find_fitting_box", boom)
        monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: None))
        tab.commit_direct_text_edit(0, bbox, "Yeni metin", 14, (0, 0, 0), False, False)
        assert "Orijinal metin" in tab.doc[0].get_text()
    finally:
        viewer.close()
