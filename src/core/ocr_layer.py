"""
AuraPDF - Aranabilir PDF metin katmanı
======================================
OCR'un okuduğu satırları sayfaya görünmez (render_mode=3) metin olarak yazar.

insert_textbox kullanılmaz: satır, kutusuna sığmazsa hiçbir şey yazmadan negatif değer döndürür
ve OCR kutuları her zaman metnin kendisi kadar dardır. Burada yükseklik ve genişlik kutuya
oturtulur; böylece arama ve seçim vurgusu taranmış yazının tam üzerine gelir.
"""

from typing import Iterable, Tuple

import pymupdf as fitz

# Kutunun bu kadarı zaten dijital metinle kaplıysa satır ikinci kez yazılmaz
_COVERED_RATIO = 0.3


def add_invisible_text(page: fitz.Page, lines: Iterable[Tuple[fitz.Rect, str]]) -> int:
    """
    (dikdörtgen, metin) satırlarını sayfaya görünmez olarak ekler ve yazılan satır sayısını döndürür.
    Dikdörtgenler sayfanın ekranda görünen (döndürülmüş) koordinatlarındadır.
    """
    rotation = page.rotation
    to_page = page.derotation_matrix
    # morph matrisi PDF'in yukarı bakan y ekseninde uygulanır; yön için b ve c'nin işareti değişir
    turn = fitz.Matrix(to_page.a, -to_page.b, -to_page.c, to_page.d, 0, 0)
    existing = [fitz.Rect(w[:4]) * page.rotation_matrix for w in page.get_text("words")]

    # "helv" MuPDF'in içindeki Nimbus Sans'tır: Türkçe harfleri içerir, sistem fontu gerektirmez
    font = fitz.Font("helv")
    line_height = font.ascender - font.descender
    written = 0
    if rotation:
        page.set_rotation(0)
    try:
        for rect, text in lines:
            rect = fitz.Rect(rect)
            text = text.strip()
            if not text or rect.is_empty or _is_covered(rect, existing):
                continue
            size = rect.height / line_height
            width = font.text_length(text, size)
            if width <= 0:
                continue
            start = fitz.Point(rect.x0, rect.y1 + font.descender * size) * to_page
            writer = fitz.TextWriter(page.rect)
            writer.append(start, text, font=font, fontsize=size)
            writer.write_text(page, render_mode=3, morph=(start, fitz.Matrix(rect.width / width, 1) * turn))
            written += 1
    finally:
        if rotation:
            page.set_rotation(rotation)
    return written


def _is_covered(rect: fitz.Rect, existing) -> bool:
    covered = sum((rect & word).get_area() for word in existing if rect.intersects(word))
    return covered > rect.get_area() * _COVERED_RATIO
