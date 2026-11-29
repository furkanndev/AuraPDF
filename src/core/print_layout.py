"""
AuraPDF - Yazdırma yerleşim (imposition) motoru
================================================
Yazdırma diyaloğundaki tüm düzen modlarını (tek sayfa boyutlandırma, N-up, kitapçık, poster)
Qt'den bağımsız olarak hesaplar. Hem "PDF olarak kaydet" hem de fiziksel yazıcı yolu aynı
yerleşimi kullanır: önce `compute_sheets` her yaprağın (çıktı sayfasının) içeriğini belirler,
ardından `build_imposed_pdf` bu yaprakları `show_pdf_page` ile geçici bir PDF'e dizer.

Tüm ölçüler PDF puanıdır (1/72 inç).
"""
from dataclasses import dataclass, field
import math
from typing import List, Optional, Sequence, Tuple

import pymupdf as fitz

Rect = Tuple[float, float, float, float]

FIT_MARGIN = 10.0        # Sığdır: kağıt kenarı boşluğu
NUP_PAD = 12.0           # N-up hücreleri arası boşluk
BOOKLET_MARGIN = 10.0    # Kitapçık yarım sayfa kenar boşluğu
POSTER_MARGIN = 18.0     # Poster parçasının kesim işareti için bırakılan kenar boşluğu
CUT_MARK_LEN = 12.0

NUP_GRIDS = {2: (2, 1), 4: (2, 2), 6: (3, 2), 9: (3, 3), 16: (4, 4)}  # yatay kağıtta (sütun, satır)


@dataclass
class PrintLayoutOptions:
    mode: str = "size"                      # size, poster, multiple, booklet
    paper: Optional[Tuple[float, float]] = (612.0, 792.0)  # None = sayfa boyutu (otomatik)
    orientation: str = "auto"               # auto, portrait, landscape
    sizing: str = "fit"                     # fit, actual, shrink, custom
    custom_scale: float = 100.0             # yüzde
    pages_per_sheet: int = 2
    page_order: str = "horiz"               # horiz, horiz_rev, vert, vert_rev
    page_border: bool = False
    poster_scale: float = 100.0             # yüzde
    poster_overlap: float = 0.0             # puan
    poster_cut_marks: bool = False
    poster_labels: bool = False
    booklet_subset: str = "both"            # both, front, back
    booklet_binding: str = "left"           # left, right, left_tall, right_tall


@dataclass
class Placement:
    page: Optional[int]                     # None = boş kitapçık sayfası
    rect: Rect                              # yaprak üzerindeki hedef dikdörtgen
    clip: Optional[Rect] = None             # kaynak sayfadan alınacak bölge (poster)
    rotate: int = 0                         # show_pdf_page açısı (saat yönü tersine)


@dataclass
class Sheet:
    width: float
    height: float
    placements: List[Placement] = field(default_factory=list)
    borders: List[Rect] = field(default_factory=list)
    cut_marks: List[Tuple[float, float, float, float]] = field(default_factory=list)
    label: Optional[str] = None

    def pages(self) -> List[Optional[int]]:
        return [pl.page for pl in self.placements]


def _orient(w: float, h: float, orientation: str, want_landscape: bool) -> Tuple[float, float]:
    if orientation == "landscape" or (orientation == "auto" and want_landscape):
        return max(w, h), min(w, h)
    return min(w, h), max(w, h)


def _fit(pw: float, ph: float, box: Rect) -> Rect:
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    s = min(bw / pw, bh / ph) if pw > 0 and ph > 0 else 1.0
    dw, dh = pw * s, ph * s
    cx, cy = x0 + (bw - dw) / 2.0, y0 + (bh - dh) / 2.0
    return (cx, cy, cx + dw, cy + dh)


def _centered(dw: float, dh: float, sw: float, sh: float) -> Rect:
    return ((sw - dw) / 2.0, (sh - dh) / 2.0, (sw + dw) / 2.0, (sh + dh) / 2.0)


def _paper_for(page_size: Tuple[float, float], opts: PrintLayoutOptions) -> Tuple[float, float]:
    return opts.paper if opts.paper else page_size


def _size_sheets(sizes, pages, opts) -> List[Sheet]:
    sheets = []
    for p in pages:
        pw, ph = sizes[p]
        sw, sh = _orient(*_paper_for((pw, ph), opts), opts.orientation, pw > ph)
        margin_box = (FIT_MARGIN, FIT_MARGIN, sw - FIT_MARGIN, sh - FIT_MARGIN)
        mode = opts.sizing
        if mode == "shrink":
            fits = pw <= margin_box[2] - margin_box[0] and ph <= margin_box[3] - margin_box[1]
            mode = "actual" if fits else "fit"
        if mode == "actual":
            rect = _centered(pw, ph, sw, sh)
        elif mode == "custom":
            f = max(opts.custom_scale, 1.0) / 100.0
            rect = _centered(pw * f, ph * f, sw, sh)
        else:
            rect = _fit(pw, ph, margin_box)
        sheets.append(Sheet(sw, sh, [Placement(p, rect)]))
    return sheets


def nup_cell_order(n: int, cols: int, rows: int, order: str) -> List[Tuple[int, int]]:
    """N-up hücrelerinin (sütun, satır) sırasını döndürür."""
    cells = []
    if order in ("vert", "vert_rev"):
        col_seq = range(cols) if order == "vert" else range(cols - 1, -1, -1)
        for c in col_seq:
            for r in range(rows):
                cells.append((c, r))
    else:
        col_seq = list(range(cols)) if order != "horiz_rev" else list(range(cols - 1, -1, -1))
        for r in range(rows):
            for c in col_seq:
                cells.append((c, r))
    return cells[:n]


def _multiple_sheets(sizes, pages, opts) -> List[Sheet]:
    n = opts.pages_per_sheet if opts.pages_per_sheet in NUP_GRIDS else 2
    base = _paper_for(sizes[pages[0]], opts) if opts.paper is None else opts.paper
    # 2 ve 6'lı düzen yatay kağıtta, diğerleri dikey kağıtta en iyi doluluğu verir.
    sw, sh = _orient(base[0], base[1], opts.orientation, n in (2, 6))
    cols, rows = NUP_GRIDS[n]
    if sh > sw:
        cols, rows = rows, cols
    cell_w = (sw - NUP_PAD * (cols + 1)) / cols
    cell_h = (sh - NUP_PAD * (rows + 1)) / rows
    cells = nup_cell_order(n, cols, rows, opts.page_order)
    sheets = []
    for i in range(0, len(pages), n):
        sheet = Sheet(sw, sh)
        for p, (c, r) in zip(pages[i:i + n], cells):
            cx = NUP_PAD + c * (cell_w + NUP_PAD)
            cy = NUP_PAD + r * (cell_h + NUP_PAD)
            cell = (cx, cy, cx + cell_w, cy + cell_h)
            sheet.placements.append(Placement(p, _fit(*sizes[p], cell)))
            if opts.page_border:
                sheet.borders.append(cell)
        sheets.append(sheet)
    return sheets


def booklet_sides(pages: Sequence[int]) -> List[Tuple[Optional[int], Optional[int]]]:
    """Tel dikiş kitapçık sırası: her yaprak için (ön sol, ön sağ), (arka sol, arka sağ).

    Sayfa sayısı 4'ün katına boş (None) sayfalarla tamamlanır.
    """
    seq: List[Optional[int]] = list(pages)
    while len(seq) % 4:
        seq.append(None)
    n = len(seq)
    sides = []
    for k in range(n // 4):
        sides.append((seq[n - 1 - 2 * k], seq[2 * k]))          # ön yüz
        sides.append((seq[2 * k + 1], seq[n - 2 - 2 * k]))      # arka yüz
    return sides


def _booklet_sheets(sizes, pages, opts) -> List[Sheet]:
    binding = opts.booklet_binding
    tall = binding.endswith("_tall")
    rtl = binding.startswith("right")
    pw0, ph0 = sizes[pages[0]]
    if opts.paper is None:
        # Otomatik kağıt: iki sayfa yan yana (veya üst üste) sığacak boyut
        base = (pw0 * 2, ph0) if not tall else (ph0, pw0 * 2)
    else:
        base = opts.paper
    sw, sh = _orient(base[0], base[1], "portrait" if tall else "landscape", False)

    sheets = []
    for side_idx, (first, second) in enumerate(booklet_sides(pages)):
        is_front = side_idx % 2 == 0
        if opts.booklet_subset == "front" and not is_front:
            continue
        if opts.booklet_subset == "back" and is_front:
            continue
        if rtl:
            first, second = second, first
        sheet = Sheet(sw, sh)
        m = BOOKLET_MARGIN
        if tall:
            halves = [(m, m, sw - m, sh / 2.0 - m), (m, sh / 2.0 + m, sw - m, sh - m)]
            rotate = -90  # saat yönünde: iç kenarlar katlama çizgisine bakar
        else:
            halves = [(m, m, sw / 2.0 - m, sh - m), (sw / 2.0 + m, m, sw - m, sh - m)]
            rotate = 0
        for p, half in zip((first, second), halves):
            if p is None:
                sheet.placements.append(Placement(None, half, rotate=rotate))
                continue
            pw, ph = sizes[p]
            if rotate:
                pw, ph = ph, pw
            sheet.placements.append(Placement(p, _fit(pw, ph, half), rotate=rotate))
        sheets.append(sheet)
    return sheets


def _poster_sheets(sizes, pages, opts) -> List[Sheet]:
    s = max(opts.poster_scale, 1.0) / 100.0
    overlap = max(opts.poster_overlap, 0.0)
    m = POSTER_MARGIN
    sheets = []
    for p in pages:
        pw, ph = sizes[p]
        big_w, big_h = pw * s, ph * s
        sw, sh = _orient(*_paper_for((pw, ph), opts), opts.orientation, pw > ph)
        tile_w, tile_h = sw - 2 * m, sh - 2 * m
        step_w, step_h = max(tile_w - overlap, 1.0), max(tile_h - overlap, 1.0)
        cols = 1 if big_w <= tile_w else math.ceil((big_w - overlap) / step_w - 1e-9)
        rows = 1 if big_h <= tile_h else math.ceil((big_h - overlap) / step_h - 1e-9)
        for r in range(rows):
            for c in range(cols):
                x0, y0 = c * step_w, r * step_h
                x1, y1 = min(x0 + tile_w, big_w), min(y0 + tile_h, big_h)
                clip = (x0 / s, y0 / s, x1 / s, y1 / s)
                rect = (m, m, m + (x1 - x0), m + (y1 - y0))
                sheet = Sheet(sw, sh, [Placement(p, rect, clip=clip)])
                if opts.poster_cut_marks:
                    sheet.cut_marks = _corner_marks(rect)
                if opts.poster_labels:
                    sheet.label = f"{p + 1}: {_row_name(r)}{c + 1}"
                sheets.append(sheet)
    return sheets


def _row_name(r: int) -> str:
    name = ""
    r += 1
    while r:
        r, rem = divmod(r - 1, 26)
        name = chr(65 + rem) + name
    return name


def _corner_marks(rect: Rect):
    x0, y0, x1, y1 = rect
    L, g = CUT_MARK_LEN, 3.0
    marks = []
    for x, dx in ((x0, -1), (x1, 1)):
        for y, dy in ((y0, -1), (y1, 1)):
            marks.append((x + dx * g, y, x + dx * (g + L), y))
            marks.append((x, y + dy * g, x, y + dy * (g + L)))
    return marks


def compute_sheets(page_sizes: Sequence[Tuple[float, float]], pages: Sequence[int],
                   opts: PrintLayoutOptions) -> List[Sheet]:
    """Seçilen sayfaları yazdırma yapraklarına yerleştirir.

    page_sizes: belge sayfa indeksine göre (genişlik, yükseklik) listesi.
    pages: yazdırılacak sayfa indeksleri (sırası korunur).
    """
    pages = [p for p in pages if 0 <= p < len(page_sizes)]
    if not pages:
        return []
    if opts.mode == "multiple":
        return _multiple_sheets(page_sizes, pages, opts)
    if opts.mode == "booklet":
        return _booklet_sheets(page_sizes, pages, opts)
    if opts.mode == "poster":
        return _poster_sheets(page_sizes, pages, opts)
    return _size_sheets(page_sizes, pages, opts)


def page_sizes_of(doc: fitz.Document) -> List[Tuple[float, float]]:
    return [(pg.rect.width, pg.rect.height) for pg in doc]


def build_imposed_pdf(src_doc: fitz.Document, sheets: Sequence[Sheet],
                      out_doc: Optional[fitz.Document] = None) -> fitz.Document:
    """Yaprakları `show_pdf_page` ile yeni (geçici) bir PDF belgesine dizer."""
    out = out_doc if out_doc is not None else fitz.open()
    for sheet in sheets:
        page = out.new_page(width=sheet.width, height=sheet.height)
        for pl in sheet.placements:
            if pl.page is None:
                continue
            clip = fitz.Rect(pl.clip) if pl.clip else None
            page.show_pdf_page(fitz.Rect(pl.rect), src_doc, pl.page, clip=clip,
                               keep_proportion=True, rotate=pl.rotate)
        for b in sheet.borders:
            page.draw_rect(fitz.Rect(b), color=(0.6, 0.6, 0.6), width=0.8)
        for (x0, y0, x1, y1) in sheet.cut_marks:
            page.draw_line(fitz.Point(x0, y0), fitz.Point(x1, y1), color=(0, 0, 0), width=0.5)
        if sheet.label:
            page.insert_text(fitz.Point(POSTER_MARGIN, sheet.height - 5), sheet.label,
                             fontsize=7, color=(0.35, 0.35, 0.35))
    return out
