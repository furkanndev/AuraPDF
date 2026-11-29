import os
import math
import tempfile
from typing import Optional, List, Dict, Any, Tuple
from PyQt6.QtWidgets import (QGraphicsItem, QMenu, QLineEdit, QMessageBox, QDialog, QVBoxLayout,
                             QHBoxLayout, QPushButton, QSlider, QLabel)
from PyQt6.QtGui import (QPainter, QColor, QPen, QBrush, QFont, QFontMetrics, QFontMetricsF,
                         QPixmap, QImage, QPainterPath, QLinearGradient, QDesktopServices)
from PyQt6.QtCore import (Qt, QRectF, QPointF, QUrl)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget

from src.core.i18n import LanguageManager
from src.ui.dialog_theme import get_theme_palette
from src.ui.icons import AuraIconFactory
from src.core.platform.fonts import ui_font_family
from src.core.platform.keys import shortcut_label


class ResizeHandle:
    """Köşe ve kenar boyutlandırma tutamacı tanımı."""
    HANDLE_SIZE = 8.0

    def __init__(self, name: str, cursor_shape: Qt.CursorShape):
        self.name = name
        self.cursor_shape = cursor_shape

    def rect(self, bounds: QRectF) -> QRectF:
        s = self.HANDLE_SIZE
        hs = s / 2.0
        x, y, w, h = bounds.x(), bounds.y(), bounds.width(), bounds.height()
        cx = x + w / 2.0
        cy = y + h / 2.0

        if self.name == "tl": return QRectF(x - hs, y - hs, s, s)
        elif self.name == "t": return QRectF(cx - hs, y - hs, s, s)
        elif self.name == "tr": return QRectF(x + w - hs, y - hs, s, s)
        elif self.name == "r": return QRectF(x + w - hs, cy - hs, s, s)
        elif self.name == "br": return QRectF(x + w - hs, y + h - hs, s, s)
        elif self.name == "b": return QRectF(cx - hs, y + h - hs, s, s)
        elif self.name == "bl": return QRectF(x - hs, y + h - hs, s, s)
        elif self.name == "l": return QRectF(x - hs, cy - hs, s, s)
        return QRectF()


HANDLES = [
    ResizeHandle("tl", Qt.CursorShape.SizeFDiagCursor),
    ResizeHandle("t", Qt.CursorShape.SizeVerCursor),
    ResizeHandle("tr", Qt.CursorShape.SizeBDiagCursor),
    ResizeHandle("r", Qt.CursorShape.SizeHorCursor),
    ResizeHandle("br", Qt.CursorShape.SizeFDiagCursor),
    ResizeHandle("b", Qt.CursorShape.SizeVerCursor),
    ResizeHandle("bl", Qt.CursorShape.SizeBDiagCursor),
    ResizeHandle("l", Qt.CursorShape.SizeHorCursor),
]


class PDFTableItem(QGraphicsItem):
    """
    PDF üzerine eklenen ve doğrudan PDF sayfası üzerinden serbestçe boyutlandırılabilen,
    hücreleri çift tıklanarak düzenlenebilen etkileşimli tablo bileşeni.
    """
    def __init__(self, tab_doc, record: Dict[str, Any]):
        super().__init__()
        self.tab_doc = tab_doc
        self.record = record

        self.rows = max(1, int(record.get("rows", 3)))
        self.cols = max(1, int(record.get("cols", 3)))
        self.cell_data: List[List[str]] = record.get("cell_data") or [
            ["" for _ in range(self.cols)] for _ in range(self.rows)
        ]
        # Eksik hücre verilerini normalize et
        while len(self.cell_data) < self.rows:
            self.cell_data.append(["" for _ in range(self.cols)])
        for r in range(self.rows):
            while len(self.cell_data[r]) < self.cols:
                self.cell_data[r].append("")

        dpi = getattr(tab_doc, 'base_render_dpi', 1.5)
        self.w = float(record.get("w", 220.0)) * dpi
        self.h = float(record.get("h", 100.0)) * dpi

        # Stil özellikleri
        self.border_color = QColor(record.get("border_color", "#7c3aed"))
        self.header_bg = QColor(record.get("header_bg", "#7c3aed"))
        self.cell_bg = QColor(record.get("cell_bg", "#ffffff"))
        raw_alt = record.get("alt_cell_bg")
        if raw_alt:
            self.alt_cell_bg = QColor(raw_alt)
        else:
            self.alt_cell_bg = self.cell_bg.darker(106) if self.cell_bg.lightness() > 128 else self.cell_bg.lighter(118)
        self.text_color = QColor(record.get("text_color", "#1e1b4b"))
        self.header_text_color = QColor(record.get("header_text_color", "#ffffff"))
        self.font_size = float(record.get("font_size", 11.0))
        self.font_family = str(record.get("font_family", "Arial"))
        self.bold = bool(record.get("bold", False))
        self.italic = bool(record.get("italic", False))
        self.underline = bool(record.get("underline", False))
        self.has_header = bool(record.get("has_header", True))
        self.alignment = str(record.get("alignment", "center")).lower()
        if self.alignment not in ("left", "center", "right"):
            self.alignment = "center"

        raw_alignments = record.get("cell_alignments")
        if isinstance(raw_alignments, list):
            self.cell_alignments: List[List[str]] = []
            for r in range(self.rows):
                row_aligns = []
                for c in range(self.cols):
                    if r < len(raw_alignments) and c < len(raw_alignments[r]) and raw_alignments[r][c] in ("left", "center", "right"):
                        row_aligns.append(str(raw_alignments[r][c]).lower())
                    else:
                        row_aligns.append(self.alignment)
                self.cell_alignments.append(row_aligns)
        else:
            self.cell_alignments = [[self.alignment for _ in range(self.cols)] for _ in range(self.rows)]

        self.setZValue(15)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, True)
        self.setAcceptHoverEvents(True)

        self._active_handle: Optional[str] = None
        self._drag_start_pos: Optional[QPointF] = None
        self._drag_start_bounds: Optional[QRectF] = None
        self._inline_editor: Optional[QLineEdit] = None
        self._editing_cell: Optional[Tuple[int, int]] = None
        self._is_moving: bool = False
        self._drag_move_start_scene: Optional[QPointF] = None
        self._item_start_pos: Optional[QPointF] = None
        self._overflow_cells: set = set()

    @property
    def page_idx(self) -> int:
        return int(self.record.get("page", 0))

    def get_cell_alignment(self, r: int, c: int) -> str:
        if 0 <= r < len(self.cell_alignments) and 0 <= c < len(self.cell_alignments[r]):
            return self.cell_alignments[r][c]
        return self.alignment

    def set_cell_alignment(self, r: int, c: int, align_val: str):
        align_clean = str(align_val).lower()
        if align_clean in ("left", "center", "right"):
            if 0 <= r < len(self.cell_alignments) and 0 <= c < len(self.cell_alignments[r]):
                self.cell_alignments[r][c] = align_clean
                self._sync_record()
                self.update()
                if hasattr(self.tab_doc, 'notify_drawings_changed'):
                    self.tab_doc.notify_drawings_changed(self.page_idx)

    def set_row_alignment(self, r: int, align_val: str):
        align_clean = str(align_val).lower()
        if align_clean in ("left", "center", "right"):
            if 0 <= r < len(self.cell_alignments):
                for c in range(len(self.cell_alignments[r])):
                    self.cell_alignments[r][c] = align_clean
                self._sync_record()
                self.update()
                if hasattr(self.tab_doc, 'notify_drawings_changed'):
                    self.tab_doc.notify_drawings_changed(self.page_idx)

    def set_col_alignment(self, c: int, align_val: str):
        align_clean = str(align_val).lower()
        if align_clean in ("left", "center", "right"):
            for r in range(len(self.cell_alignments)):
                if c < len(self.cell_alignments[r]):
                    self.cell_alignments[r][c] = align_clean
            self._sync_record()
            self.update()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.page_idx)

    def set_all_cells_alignment(self, align_val: str):
        align_clean = str(align_val).lower()
        if align_clean in ("left", "center", "right"):
            self.alignment = align_clean
            self.record["alignment"] = align_clean
            for r in range(self.rows):
                for c in range(self.cols):
                    if r < len(self.cell_alignments) and c < len(self.cell_alignments[r]):
                        self.cell_alignments[r][c] = align_clean
            self._sync_record()
            self.update()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.page_idx)

    def set_alignment(self, align_val: str):
        self.set_all_cells_alignment(align_val)

    def align_to_page(self, mode: str):
        """Tabloyu sayfada yatayda ortalar, sol veya sağ kenara yaslar."""
        p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.page_idx) if self.tab_doc else None
        if not p_info:
            return
        page_left = p_info.get('left', 0.0)
        page_top = p_info.get('top', 0.0)
        page_w = p_info.get('width', 600.0)
        page_h = p_info.get('height', 800.0)
        margin = 20.0

        cur_x = self.pos().x()
        cur_y = self.pos().y()

        if mode == "center":
            new_x = page_left + max(0.0, (page_w - self.w) / 2.0)
            new_y = cur_y
        elif mode == "left":
            new_x = page_left + margin
            new_y = cur_y
        elif mode == "right":
            new_x = page_left + max(margin, page_w - self.w - margin)
            new_y = cur_y
        elif mode == "top":
            new_x = cur_x
            new_y = page_top + margin
        else:
            return

        self.setPos(QPointF(new_x, new_y))
        self._sync_record()
        self.update()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.page_idx)
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

    def boundingRect(self) -> QRectF:
        pad = 8.0
        return QRectF(-pad, -pad, self.w + pad * 2, self.h + pad * 2)

    def tableRect(self) -> QRectF:
        return QRectF(0, 0, self.w, self.h)

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        row_h = self.h / max(1, self.rows)
        col_w = self.w / max(1, self.cols)

        # 1. Hücre arka planları
        for r in range(self.rows):
            for c in range(self.cols):
                rx = round(c * col_w)
                ry = round(r * row_h)
                rw = round((c + 1) * col_w) - rx
                rh = round((r + 1) * row_h) - ry
                cell_rect = QRectF(rx, ry, rw, rh)

                if r == 0 and self.has_header:
                    bg = self.header_bg
                elif r % 2 == 1:
                    bg = self.alt_cell_bg
                else:
                    bg = self.cell_bg

                painter.fillRect(cell_rect, bg)

        # 2. Hücre çerçeve çizgileri (Net, belirgin ve tam seçilen kenarlık renginde)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setBrush(Qt.BrushStyle.NoBrush)  # ÖNEMLİ: Arka planı asla beyazla ezmesin
        grid_pen = QPen(self.border_color, 2.0, Qt.PenStyle.SolidLine)
        grid_pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(grid_pen)

        # Her hücrenin kendi sınır çizgilerini çiz
        for r in range(self.rows):
            for c in range(self.cols):
                rx = round(c * col_w)
                ry = round(r * row_h)
                rw = round((c + 1) * col_w) - rx
                rh = round((r + 1) * row_h) - ry
                painter.drawRect(QRectF(rx, ry, rw, rh))

        # Dış sınır çerçevesi (Kenarlık renginde, belirgin)
        outer_pen = QPen(self.border_color, 2.5, Qt.PenStyle.SolidLine)
        outer_pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(outer_pen)
        painter.drawRect(QRectF(0, 0, round(self.w), round(self.h)))

        # 3. Hücre metinleri
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        font = QFont(self.font_family, int(max(6, self.font_size)))
        font.setBold(self.bold)
        font.setItalic(self.italic)
        font.setUnderline(self.underline)

        header_font = QFont(self.font_family, int(max(6, self.font_size)), QFont.Weight.Bold if not self.bold else QFont.Weight.Black)
        header_font.setItalic(self.italic)
        header_font.setUnderline(self.underline)

        for r in range(self.rows):
            is_hdr = (r == 0 and self.has_header)
            painter.setFont(header_font if is_hdr else font)

            # Kontrast korumalı metin rengi
            if is_hdr:
                h_pen = self.header_text_color
                if self.header_bg.lightness() < 130 and h_pen.lightness() < 100:
                    h_pen = QColor("#ffffff")
                elif self.header_bg.lightness() >= 130 and h_pen.lightness() > 180:
                    h_pen = QColor("#0f172a")
                painter.setPen(h_pen)
            else:
                c_pen = self.text_color
                row_bg = self.alt_cell_bg if r % 2 == 1 else self.cell_bg
                if row_bg.lightness() > 160 and c_pen.lightness() > 200:
                    c_pen = QColor("#0f172a")
                elif row_bg.lightness() <= 100 and c_pen.lightness() < 60:
                    c_pen = QColor("#f8fafc")
                painter.setPen(c_pen)

            for c in range(self.cols):
                if self._editing_cell == (r, c):
                    continue  # Düzenlenen hücreyi editor çiziyor
                txt = self.cell_data[r][c]
                if txt:
                    rx = round(c * col_w)
                    ry = round(r * row_h)
                    rw = round((c + 1) * col_w) - rx
                    rh = round((r + 1) * row_h) - ry
                    cell_rect = QRectF(rx, ry, rw, rh)

                    # Hücre dışına taşmayı kesin olarak engelle (Hard clipping)
                    painter.save()
                    painter.setClipRect(cell_rect)

                    avail_w = rw - 8
                    avail_h = rh - 4
                    is_cell_overflow = False

                    if avail_w > 2 and avail_h > 2:
                        cell_align = self.get_cell_alignment(r, c)
                        align_flag = Qt.AlignmentFlag.AlignVCenter
                        if cell_align == "left":
                            align_flag |= Qt.AlignmentFlag.AlignLeft
                        elif cell_align == "right":
                            align_flag |= Qt.AlignmentFlag.AlignRight
                        else:
                            align_flag |= Qt.AlignmentFlag.AlignHCenter

                        fm = QFontMetricsF(painter.font())
                        line_h = fm.height()
                        if txt:
                            if line_h > avail_h + 1:
                                is_cell_overflow = True
                            else:
                                lines = txt.split('\n')
                                max_lines = max(1, int(avail_h // line_h))
                                if len(lines) > max_lines:
                                    is_cell_overflow = True

                                drawable_lines = []
                                for line in lines[:max_lines]:
                                    if fm.horizontalAdvance(line) > avail_w + 1:
                                        is_cell_overflow = True
                                        elided = fm.elidedText(line, Qt.TextElideMode.ElideRight, avail_w)
                                        drawable_lines.append(elided)
                                    else:
                                        drawable_lines.append(line)

                                if drawable_lines:
                                    fit_txt = "\n".join(drawable_lines)
                                    rect = QRectF(rx + 4, ry + 2, avail_w, avail_h)
                                    painter.drawText(rect, align_flag, fit_txt)

                    if is_cell_overflow:
                        if widget is not None:
                            if not hasattr(self, '_overflow_cells'):
                                self._overflow_cells = set()
                            self._overflow_cells.add((r, c))
                        # Hücre sağ üst köşesinde zarif ve net kehribar uyarı üçgeni çiz
                        warn_path = QPainterPath()
                        warn_path.moveTo(rx + rw, ry)
                        warn_path.lineTo(rx + rw - 8, ry)
                        warn_path.lineTo(rx + rw, ry + 8)
                        warn_path.closeSubpath()
                        painter.fillPath(warn_path, QColor("#f59e0b"))
                    else:
                        if widget is not None and hasattr(self, '_overflow_cells'):
                            self._overflow_cells.discard((r, c))

                    painter.restore()

        # 4. Seçim ve Boyutlandırma Tutamaçları
        if self.isSelected():
            # Dış mavi vurgu çizgisi
            sel_pen = QPen(QColor("#38bdf8"), 1.8, Qt.PenStyle.DashLine)
            painter.setPen(sel_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(-1.5, -1.5, self.w + 3, self.h + 3))

            # 8 Tutamaç (Handle)
            handle_pen = QPen(QColor("#0284c7"), 1.2)
            handle_brush = QBrush(QColor("#ffffff"))
            painter.setPen(handle_pen)
            painter.setBrush(handle_brush)
            bounds = self.tableRect()
            for h in HANDLES:
                painter.drawRect(h.rect(bounds))

        painter.restore()

    def _get_handle_at(self, pos) -> Optional[str]:
        if not self.isSelected():
            return None
        if not isinstance(pos, QPointF):
            pos = QPointF(pos)
        bounds = self.tableRect()
        for h in HANDLES:
            if h.rect(bounds).contains(pos):
                return h.name
        return None

    def hoverMoveEvent(self, event):
        pos = event.pos()
        if not isinstance(pos, QPointF):
            pos = QPointF(pos)
        h_name = self._get_handle_at(pos)
        if h_name:
            for h in HANDLES:
                if h.name == h_name:
                    self.setCursor(h.cursor_shape)
                    self.setToolTip("")
                    return
        elif self.tableRect().contains(pos):
            self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.PointingHandCursor)
            row_h = self.h / max(1, self.rows)
            col_w = self.w / max(1, self.cols)
            cr = int(pos.y() // row_h) if row_h > 0 else 0
            cc = int(pos.x() // col_w) if col_w > 0 else 0
            if 0 <= cr < self.rows and 0 <= cc < self.cols and (cr, cc) in getattr(self, '_overflow_cells', set()):
                cell_txt = self.cell_data[cr][cc]
                warn_tip = LanguageManager.tr("table_cell_text_overflow_tip")
                warn_lbl = LanguageManager.tr("warning")
                self.setToolTip(f"{cell_txt}\n\n[{warn_lbl}]: {warn_tip}")
            else:
                self.setToolTip("")
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.setToolTip("")
        try:
            super().hoverMoveEvent(event)
        except Exception:
            pass

    def hoverLeaveEvent(self, event):
        self.setToolTip("")
        try:
            super().hoverLeaveEvent(event)
        except Exception:
            pass

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            if value:
                if hasattr(self.tab_doc, 'active_text_item') and self.tab_doc.active_text_item:
                    if hasattr(self.tab_doc.active_text_item, 'finish_editing'):
                        try:
                            self.tab_doc.active_text_item.finish_editing()
                        except Exception:
                            pass
                    self.tab_doc.active_text_item = None
                if hasattr(self.tab_doc, 'last_text_item'):
                    self.tab_doc.last_text_item = self
                main_win = getattr(self.tab_doc, 'main_window', None)
                if main_win and hasattr(main_win, 'text_popup') and main_win.text_popup.isVisible():
                    main_win.text_popup.sync_with_item_selection(self)
            else:
                if getattr(self.tab_doc, 'active_text_item', None) is self:
                    self.tab_doc.active_text_item = None
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.tab_doc:
            page_idx = self.record.get("page", 0)
            page_positions = getattr(self.tab_doc, 'page_positions', {})
            if page_positions and page_idx in page_positions:
                p = page_positions[page_idx]
                min_x = p.get('left', 0.0)
                max_x = min_x + max(0.0, p.get('width', 0.0) - self.w)
                min_y = p.get('top', 0.0)
                max_y = min_y + max(0.0, p.get('height', 0.0) - self.h)
                clamped_x = max(min_x, min(value.x(), max_x))
                clamped_y = max(min_y, min(value.y(), max_y))
                return QPointF(clamped_x, clamped_y)
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
        return super().itemChange(change, value)

    def get_selection_format(self) -> Dict[str, Any]:
        return {
            "bold": self.bold,
            "italic": self.italic,
            "underline": self.underline,
            "font_size": self.font_size,
            "color": self.text_color,
            "font_family": self.font_family,
        }

    def apply_format_to_selection(self, *, bold=None, italic=None, underline=None, font_size=None, color=None, font_family=None):
        changed = False
        if bold is not None:
            self.bold = bool(bold)
            changed = True
        if italic is not None:
            self.italic = bool(italic)
            changed = True
        if underline is not None:
            self.underline = bool(underline)
            changed = True
        if font_size is not None and font_size > 0:
            self.font_size = float(font_size)
            changed = True
        if color is not None:
            col = QColor(color) if not isinstance(color, QColor) else color
            if col.isValid():
                self.text_color = col
                if hasattr(self, '_editing_cell') and self._editing_cell and self._editing_cell[0] == 0 and self.has_header:
                    self.header_text_color = col
                elif self.header_bg.lightness() > 140:
                    self.header_text_color = col
                changed = True
        if font_family is not None:
            self.font_family = str(font_family)
            changed = True
        if changed:
            self._sync_record()
            self.update()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def mousePressEvent(self, event):
        if hasattr(self.tab_doc, 'active_text_item') and self.tab_doc.active_text_item:
            if hasattr(self.tab_doc.active_text_item, 'finish_editing'):
                try:
                    self.tab_doc.active_text_item.finish_editing()
                except Exception:
                    pass
            self.tab_doc.active_text_item = None
        if hasattr(self.tab_doc, 'last_text_item'):
            self.tab_doc.last_text_item = self
        main_win = getattr(self.tab_doc, 'main_window', None)
        if main_win and hasattr(main_win, 'text_popup') and main_win.text_popup.isVisible():
            main_win.text_popup.sync_with_item_selection(self)

        pos = event.pos()
        if not isinstance(pos, QPointF):
            pos = QPointF(pos)

        if event.button() == Qt.MouseButton.LeftButton:
            h_name = self._get_handle_at(pos)
            if h_name:
                self._active_handle = h_name
                self._drag_start_pos = event.scenePos()
                self._drag_start_bounds = QRectF(self.pos().x(), self.pos().y(), self.w, self.h)
                event.accept()
                return
            elif self.tableRect().contains(pos):
                self._is_moving = True
                self._drag_move_start_scene = event.scenePos()
                self._item_start_pos = self.pos()
                self.setSelected(True)
                self.setFocus()
                event.accept()
                return
        super().mousePressEvent(event)
        self.setFocus()

    def keyPressEvent(self, event):
        if not getattr(self, '_inline_editor', None):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_C:
                if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                    self.tab_doc.copy_selected_item(self)
                    event.accept()
                    return
            if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                self.delete_self()
                event.accept()
                return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        if self._active_handle and self._drag_start_pos and self._drag_start_bounds:
            if self.tab_doc and hasattr(self.tab_doc, 'auto_scroll_during_drag'):
                self.tab_doc.auto_scroll_during_drag(event.scenePos())
            delta = event.scenePos() - self._drag_start_pos
            orig = self._drag_start_bounds

            page_positions = getattr(self.tab_doc, 'page_positions', {}) if self.tab_doc else {}
            if page_positions:
                margin = 200.0
                min_x = min(p.get('left', 0.0) for p in page_positions.values()) - margin
                max_x = max(p.get('right', p.get('left', 0.0) + p.get('width', 0.0)) for p in page_positions.values()) + margin
                min_y = min(p.get('top', 0.0) for p in page_positions.values()) - margin
                max_y = max(p.get('bottom', p.get('top', 0.0) + p.get('height', 0.0)) for p in page_positions.values()) + margin
            else:
                min_x, max_x, min_y, max_y = -500.0, 50000.0, -500.0, 50000.0

            new_x = orig.x()
            new_y = orig.y()
            new_w = orig.width()
            new_h = orig.height()

            min_w = max(40.0, self.cols * 18.0)
            min_h = max(24.0, self.rows * 14.0)

            h = self._active_handle
            if "r" in h:
                new_w = max(min_w, orig.width() + delta.x())
            if "l" in h:
                diff = min(orig.width() - min_w, delta.x())
                new_x = orig.x() + diff
                new_w = orig.width() - diff
            if "b" in h:
                new_h = max(min_h, orig.height() + delta.y())
            if "t" in h:
                diff = min(orig.height() - min_h, delta.y())
                new_y = orig.y() + diff
                new_h = orig.height() - diff

            new_x = max(min_x, min(new_x, max_x - min_w))
            new_y = max(min_y, min(new_y, max_y - min_h))
            new_w = max(min_w, min(new_w, max_x - new_x))
            new_h = max(min_h, min(new_h, max_y - new_y))

            if self.tab_doc and hasattr(self.tab_doc, 'compute_smart_snap_resize'):
                new_x, new_y, new_w, new_h, guides = self.tab_doc.compute_smart_snap_resize(
                    ignore_item=self,
                    handle=h,
                    cand_x=new_x,
                    cand_y=new_y,
                    cand_w=new_w,
                    cand_h=new_h,
                    orig_bounds=orig,
                    page_idx=self.record.get("page", 0),
                    min_w=min_w,
                    min_h=min_h,
                    snap_to_grid=True
                )
                if hasattr(self.tab_doc, 'show_alignment_guides'):
                    self.tab_doc.show_alignment_guides(guides)

            self.prepareGeometryChange()
            self.setPos(new_x, new_y)
            self.w = new_w
            self.h = new_h
            self.update()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            event.accept()
            return
        elif getattr(self, '_is_moving', False) and hasattr(self, '_drag_move_start_scene') and self._drag_move_start_scene is not None:
            page_idx = self.page_idx
            if self.tab_doc and hasattr(self.tab_doc, 'auto_scroll_during_drag'):
                self.tab_doc.auto_scroll_during_drag(event.scenePos(), page_idx=page_idx)
            delta = event.scenePos() - self._drag_move_start_scene
            raw_pos = self._item_start_pos + delta

            page_positions = getattr(self.tab_doc, 'page_positions', {}) if self.tab_doc else {}
            if page_positions and page_idx in page_positions:
                p = page_positions[page_idx]
                min_x = p.get('left', 0.0)
                max_x = min_x + max(0.0, p.get('width', 0.0) - self.w)
                min_y = p.get('top', 0.0)
                max_y = min_y + max(0.0, p.get('height', 0.0) - self.h)
                raw_pos = QPointF(max(min_x, min(raw_pos.x(), max_x)), max(min_y, min(raw_pos.y(), max_y)))

            if self.tab_doc and hasattr(self.tab_doc, 'compute_smart_snap'):
                new_pos, guides = self.tab_doc.compute_smart_snap(
                    ignore_item=self,
                    raw_pos=raw_pos,
                    w=self.w,
                    h=self.h,
                    page_idx=page_idx,
                    snap_to_grid=True
                )
                self.setPos(new_pos)
                if hasattr(self.tab_doc, 'show_alignment_guides'):
                    self.tab_doc.show_alignment_guides(guides)
            else:
                self.setPos(raw_pos)

            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(page_idx)
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._active_handle:
            self._active_handle = None
            self._drag_start_pos = None
            self._drag_start_bounds = None
            if self.tab_doc and hasattr(self.tab_doc, 'clear_alignment_guides'):
                self.tab_doc.clear_alignment_guides()
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
            event.accept()
            return
        if getattr(self, '_is_moving', False):
            self._is_moving = False
            self._drag_move_start_scene = None
            self._item_start_pos = None
            if self.tab_doc and hasattr(self.tab_doc, 'clear_alignment_guides'):
                self.tab_doc.clear_alignment_guides()
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
        super().mouseReleaseEvent(event)
        self._sync_record()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def mouseDoubleClickEvent(self, event):
        """Çift tıklandığında tıklanan hücreyi düzenle."""
        pos = event.pos()
        if not self.tableRect().contains(pos):
            return

        row_h = self.h / max(1, self.rows)
        col_w = self.w / max(1, self.cols)
        r = int(pos.y() // row_h)
        c = int(pos.x() // col_w)

        if 0 <= r < self.rows and 0 <= c < self.cols:
            self.start_cell_editing(r, c)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def start_cell_editing(self, r: int, c: int):
        self.finish_cell_editing()
        self._editing_cell = (r, c)

        view = getattr(self.tab_doc, 'view', None)
        if not view:
            return

        row_h = self.h / max(1, self.rows)
        col_w = self.w / max(1, self.cols)
        cell_rect_item = QRectF(c * col_w, r * row_h, col_w, row_h)
        cell_scene_rect = self.mapRectToScene(cell_rect_item)
        view_rect = view.mapFromScene(cell_scene_rect).boundingRect()

        editor = QLineEdit(view.viewport())
        editor.setStyleSheet("""
            QLineEdit {
                background-color: #0f172a;
                color: #ffffff;
                border: 2px solid #38bdf8;
                border-radius: 3px;
                padding: 2px 4px;
                font-family: Arial;
                font-size: 12px;
            }
        """)
        editor.setText(self.cell_data[r][c])
        cell_align = self.get_cell_alignment(r, c)
        if cell_align == "left":
            editor.setAlignment(Qt.AlignmentFlag.AlignLeft)
        elif cell_align == "right":
            editor.setAlignment(Qt.AlignmentFlag.AlignRight)
        else:
            editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        editor.setGeometry(view_rect.adjusted(1, 1, -1, -1))
        editor.selectAll()
        editor.setFocus()

        def _on_editor_text_edited(new_text):
            fm = QFontMetrics(editor.font())
            max_w = view_rect.width() - 8
            if max_w > 10 and fm.horizontalAdvance(new_text) > max_w:
                editor.setStyleSheet("""
                    QLineEdit {
                        background-color: #1e1b4b;
                        color: #ffffff;
                        border: 2px solid #f59e0b;
                        border-radius: 3px;
                        padding: 2px 4px;
                        font-family: Arial;
                        font-size: 12px;
                    }
                """)
                editor.setToolTip(LanguageManager.tr("table_cell_text_overflow_tip"))
            else:
                editor.setStyleSheet("""
                    QLineEdit {
                        background-color: #0f172a;
                        color: #ffffff;
                        border: 2px solid #38bdf8;
                        border-radius: 3px;
                        padding: 2px 4px;
                        font-family: Arial;
                        font-size: 12px;
                    }
                """)
                editor.setToolTip("")

        editor.textEdited.connect(_on_editor_text_edited)
        _on_editor_text_edited(editor.text())
        editor.returnPressed.connect(self.finish_cell_editing)
        editor.editingFinished.connect(self.finish_cell_editing)

        self._inline_editor = editor
        editor.show()

    def finish_cell_editing(self):
        if self._inline_editor and self._editing_cell:
            r, c = self._editing_cell
            editor = self._inline_editor
            self._inline_editor = None
            self._editing_cell = None
            try:
                new_text = editor.text().strip()
                if 0 <= r < len(self.cell_data) and 0 <= c < len(self.cell_data[r]):
                    self.cell_data[r][c] = new_text
            except Exception:
                pass
            try:
                editor.deleteLater()
            except Exception:
                pass
            self._sync_record()
            try:
                self.update()
            except Exception:
                pass
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                try:
                    self.tab_doc.notify_drawings_changed(self.record.get("page"))
                except Exception:
                    pass

    def contextMenuEvent(self, event):
        pos = event.pos()
        row_h = self.h / max(1, self.rows)
        col_w = self.w / max(1, self.cols)
        click_r = int(pos.y() // row_h) if self.h > 0 else 0
        click_c = int(pos.x() // col_w) if self.w > 0 else 0
        click_r = max(0, min(click_r, self.rows - 1))
        click_c = max(0, min(click_c, self.cols - 1))

        menu = QMenu()
        menu.setStyleSheet("""
            QMenu { background-color: #1e1e24; color: #ffffff; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #2563eb; }
        """)

        act_style = menu.addAction(LanguageManager.tr("table_style_menu"))
        act_edit = menu.addAction(LanguageManager.tr("table_edit_cell"))

        # 1. Seçili Hücreyi Hizala
        cur_cell_align = self.get_cell_alignment(click_r, click_c)
        cell_align_menu = menu.addMenu(LanguageManager.tr("table_selected_cell_alignment", row=click_r + 1, col=click_c + 1))
        act_cell_left = cell_align_menu.addAction(AuraIconFactory.icon_align_left(16), LanguageManager.tr("table_align_left"))
        act_cell_left.setCheckable(True)
        act_cell_left.setChecked(cur_cell_align == "left")

        act_cell_center = cell_align_menu.addAction(AuraIconFactory.icon_align_center(16), LanguageManager.tr("table_align_center"))
        act_cell_center.setCheckable(True)
        act_cell_center.setChecked(cur_cell_align == "center")

        act_cell_right = cell_align_menu.addAction(AuraIconFactory.icon_align_right(16), LanguageManager.tr("table_align_right"))
        act_cell_right.setCheckable(True)
        act_cell_right.setChecked(cur_cell_align == "right")

        # 2. Sütunu Hizala
        col_align_menu = menu.addMenu(LanguageManager.tr("table_column_alignment", col=click_c + 1))
        act_col_left = col_align_menu.addAction(AuraIconFactory.icon_align_left(16), LanguageManager.tr("table_align_left"))
        act_col_center = col_align_menu.addAction(AuraIconFactory.icon_align_center(16), LanguageManager.tr("table_align_center"))
        act_col_right = col_align_menu.addAction(AuraIconFactory.icon_align_right(16), LanguageManager.tr("table_align_right"))

        # 3. Tüm Tabloyu Hizala
        all_align_menu = menu.addMenu(LanguageManager.tr("table_all_cells_alignment"))
        act_all_left = all_align_menu.addAction(AuraIconFactory.icon_align_left(16), LanguageManager.tr("table_align_left"))
        act_all_left.setCheckable(True)
        act_all_left.setChecked(self.alignment == "left")

        act_all_center = all_align_menu.addAction(AuraIconFactory.icon_align_center(16), LanguageManager.tr("table_align_center"))
        act_all_center.setCheckable(True)
        act_all_center.setChecked(self.alignment == "center")

        act_all_right = all_align_menu.addAction(AuraIconFactory.icon_align_right(16), LanguageManager.tr("table_align_right"))
        act_all_right.setCheckable(True)
        act_all_right.setChecked(self.alignment == "right")

        page_align_menu = menu.addMenu(LanguageManager.tr("table_align_to_page"))
        act_page_center = page_align_menu.addAction(LanguageManager.tr("table_align_page_center"))
        act_page_left = page_align_menu.addAction(LanguageManager.tr("table_align_page_left"))
        act_page_right = page_align_menu.addAction(LanguageManager.tr("table_align_page_right"))

        menu.addSeparator()
        act_grid = menu.addAction(AuraIconFactory.icon_all_grid(), LanguageManager.tr("align_to_grid"))

        menu.addSeparator()
        act_add_row = menu.addAction(LanguageManager.tr("table_add_row"))
        act_del_row = menu.addAction(LanguageManager.tr("table_del_row"))
        act_add_col = menu.addAction(LanguageManager.tr("table_add_col"))
        act_del_col = menu.addAction(LanguageManager.tr("table_del_col"))
        menu.addSeparator()
        act_copy = menu.addAction(AuraIconFactory.icon_copy(), LanguageManager.tr("ui_copy_item") + shortcut_label(" (Ctrl+C)"))
        menu.addSeparator()
        act_del_table = menu.addAction(AuraIconFactory.icon_trash("#ef4444"), LanguageManager.tr("table_delete"))

        action = menu.exec(event.screenPos())
        if action == act_style:
            from src.ui.dialogs.media_dialogs import TableStyleDialog
            dlg = TableStyleDialog(self, parent=None, initial_cell=(click_r, click_c))
            dlg.exec()
        elif action == act_edit:
            self.start_cell_editing(click_r, click_c)
        elif action == act_cell_left:
            self.set_cell_alignment(click_r, click_c, "left")
        elif action == act_cell_center:
            self.set_cell_alignment(click_r, click_c, "center")
        elif action == act_cell_right:
            self.set_cell_alignment(click_r, click_c, "right")
        elif action == act_col_left:
            self.set_col_alignment(click_c, "left")
        elif action == act_col_center:
            self.set_col_alignment(click_c, "center")
        elif action == act_col_right:
            self.set_col_alignment(click_c, "right")
        elif action == act_all_left:
            self.set_all_cells_alignment("left")
        elif action == act_all_center:
            self.set_all_cells_alignment("center")
        elif action == act_all_right:
            self.set_all_cells_alignment("right")
        elif action == act_page_center:
            self.align_to_page("center")
        elif action == act_page_left:
            self.align_to_page("left")
        elif action == act_page_right:
            self.align_to_page("right")
        elif action == act_grid:
            if self.tab_doc and hasattr(self.tab_doc, 'snap_item_to_grid'):
                self.tab_doc.snap_item_to_grid(self, self.page_idx)
        elif action == act_add_row:
            self.add_row(click_r + 1)
        elif action == act_del_row:
            self.delete_row(click_r)
        elif action == act_add_col:
            self.add_col(click_c + 1)
        elif action == act_del_col:
            self.delete_col(click_c)
        elif action == act_copy:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
        elif action == act_del_table:
            self.delete_self()

    def add_row(self, at_idx: int):
        at_idx = max(0, min(at_idx, self.rows))
        self.prepareGeometryChange()
        self.rows += 1
        self.cell_data.insert(at_idx, ["" for _ in range(self.cols)])
        self.cell_alignments.insert(at_idx, [self.alignment for _ in range(self.cols)])
        added_h = max(20.0, self.h / (self.rows - 1))
        p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
        if p_info:
            page_top = p_info.get('top', 0.0)
            page_h = p_info.get('height', 10000.0)
            target_h = min(self.h + added_h, page_h)
            cur_y = self.pos().y()
            if cur_y + target_h > page_top + page_h:
                new_y = max(page_top, page_top + page_h - target_h)
                self.setPos(self.pos().x(), new_y)
            self.h = target_h
        else:
            self.h += added_h
        self._sync_record()
        self.update()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def delete_row(self, at_idx: int):
        if self.rows <= 1:
            QMessageBox.information(None, LanguageManager.tr("info"), LanguageManager.tr("ui_tabloda_en_az_1_satir_bulunmalidir"))
            return
        at_idx = max(0, min(at_idx, self.rows - 1))
        self.prepareGeometryChange()
        row_h = self.h / self.rows
        self.rows -= 1
        self.cell_data.pop(at_idx)
        if at_idx < len(self.cell_alignments):
            self.cell_alignments.pop(at_idx)
        self.h = max(24.0, self.h - row_h)
        self._sync_record()
        self.update()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def add_col(self, at_idx: int):
        at_idx = max(0, min(at_idx, self.cols))
        self.prepareGeometryChange()
        self.cols += 1
        for r in range(self.rows):
            self.cell_data[r].insert(at_idx, "")
            if r < len(self.cell_alignments):
                self.cell_alignments[r].insert(at_idx, self.alignment)
        added_w = max(40.0, self.w / (self.cols - 1))
        p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
        if p_info:
            page_left = p_info.get('left', 0.0)
            page_w = p_info.get('width', 10000.0)
            target_w = min(self.w + added_w, page_w)
            cur_x = self.pos().x()
            if cur_x + target_w > page_left + page_w:
                new_x = max(page_left, page_left + page_w - target_w)
                self.setPos(new_x, self.pos().y())
            self.w = target_w
        else:
            self.w += added_w
        self._sync_record()
        self.update()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def delete_col(self, at_idx: int):
        if self.cols <= 1:
            QMessageBox.information(None, LanguageManager.tr("info"), LanguageManager.tr("ui_tabloda_en_az_1_sutun_bulunmalidir"))
            return
        at_idx = max(0, min(at_idx, self.cols - 1))
        self.prepareGeometryChange()
        col_w = self.w / self.cols
        self.cols -= 1
        for r in range(self.rows):
            self.cell_data[r].pop(at_idx)
            if r < len(self.cell_alignments) and at_idx < len(self.cell_alignments[r]):
                self.cell_alignments[r].pop(at_idx)
        self.w = max(40.0, self.w - col_w)
        self._sync_record()
        self.update()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def delete_self(self):
        if self.tab_doc and self.record in self.tab_doc.drawings:
            self.tab_doc.drawings.remove(self.record)
            if self.scene():
                self.scene().removeItem(self)
            self.tab_doc.push_undo_action({"type": "erase", "deleted_items": [self.record]})
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def _sync_record(self):
        dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
        p_info = self.tab_doc.page_positions.get(self.record.get("page", 0)) if self.tab_doc else None
        page_left = p_info.get('left', 0.0) if p_info else 0.0
        page_top = p_info.get('top', 0.0) if p_info else 0.0
        page_pdf_w = (p_info['width'] / dpi) if p_info else 10000.0
        page_pdf_h = (p_info['height'] / dpi) if p_info else 10000.0

        pos = self.pos()
        item_w = min(self.w / dpi, page_pdf_w)
        item_h = min(self.h / dpi, page_pdf_h)
        item_x = max(0.0, min((pos.x() - page_left) / dpi, max(0.0, page_pdf_w - item_w)))
        item_y = max(0.0, min((pos.y() - page_top) / dpi, max(0.0, page_pdf_h - item_h)))

        self.record["x"] = item_x
        self.record["y"] = item_y
        self.record["w"] = item_w
        self.record["h"] = item_h
        self.record["rows"] = self.rows
        self.record["cols"] = self.cols
        self.record["cell_data"] = [list(row) for row in self.cell_data]
        self.record["alignment"] = self.alignment
        self.record["cell_alignments"] = [list(row) for row in self.cell_alignments]
        self.record["font_size"] = self.font_size
        self.record["font_family"] = self.font_family
        self.record["bold"] = self.bold
        self.record["italic"] = self.italic
        self.record["underline"] = self.underline
        self.record["border_color"] = self.border_color.name()
        self.record["header_bg"] = self.header_bg.name()
        self.record["cell_bg"] = self.cell_bg.name()
        self.record["alt_cell_bg"] = self.alt_cell_bg.name()
        self.record["text_color"] = self.text_color.name()
        self.record["header_text_color"] = self.header_text_color.name()
        self.record["item_ref"] = self


class PDFResizableImageItem(QGraphicsItem):
    """
    Kullanıcının doğrudan PDF üzerinde serbestçe boyutlandırabildiği ve taşıyabildiği
    görsel (bilgisayardan / URL) ve emoji/GIF bileşeni.
    """
    def __init__(self, tab_doc, record: Dict[str, Any]):
        super().__init__()
        self.tab_doc = tab_doc
        self.record = record

        dpi = getattr(tab_doc, 'base_render_dpi', 1.5)
        self.w = float(record.get("w", 120.0)) * dpi
        self.h = float(record.get("h", 120.0)) * dpi

        self.pixmap = QPixmap()
        img_bytes = record.get("image_bytes")
        if img_bytes:
            img = QImage()
            img.loadFromData(img_bytes)
            self.pixmap = QPixmap.fromImage(img)

        self.aspect_ratio = (self.w / max(1.0, self.h)) if self.h > 0 else 1.0
        if not self.pixmap.isNull() and self.pixmap.height() > 0:
            self.aspect_ratio = self.pixmap.width() / self.pixmap.height()

        self.keep_aspect_ratio = bool(record.get("keep_aspect", True))

        # Animasyonlu GIF desteği (QMovie)
        self.movie = None
        self._movie_buf = None
        self._movie_ba = None
        if img_bytes and (img_bytes.startswith(b"GIF87a") or img_bytes.startswith(b"GIF89a")):
            try:
                from PyQt6.QtGui import QMovie
                from PyQt6.QtCore import QBuffer, QByteArray
                self._movie_ba = QByteArray(img_bytes)
                self._movie_buf = QBuffer(self._movie_ba)
                self._movie_buf.open(QBuffer.OpenModeFlag.ReadOnly)
                self.movie = QMovie(self._movie_buf, QByteArray(b"GIF"))
                if self.movie.isValid():
                    self.movie.frameChanged.connect(self._on_movie_frame)
                    self.movie.start()
            except Exception:
                self.movie = None

        self.setZValue(14)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, True)
        self.setAcceptHoverEvents(True)

        self._active_handle: Optional[str] = None
        self._drag_start_pos: Optional[QPointF] = None
        self._drag_start_bounds: Optional[QRectF] = None
        self._is_moving: bool = False
        self._drag_move_start_scene: Optional[QPointF] = None
        self._item_start_pos: Optional[QPointF] = None

    def boundingRect(self) -> QRectF:
        pad = 8.0
        return QRectF(-pad, -pad, self.w + pad * 2, self.h + pad * 2)

    def imageRect(self) -> QRectF:
        return QRectF(0, 0, self.w, self.h)

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        if not self.pixmap.isNull():
            painter.drawPixmap(QRectF(0, 0, self.w, self.h).toRect(), self.pixmap)
        else:
            painter.fillRect(QRectF(0, 0, self.w, self.h), QColor("#334155"))
            painter.setPen(QColor("#94a3b8"))
            painter.drawText(QRectF(0, 0, self.w, self.h), Qt.AlignmentFlag.AlignCenter, "Görsel")

        # Seçim ve Tutamaçlar
        if self.isSelected():
            sel_pen = QPen(QColor("#38bdf8"), 1.8, Qt.PenStyle.DashLine)
            painter.setPen(sel_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(-1.0, -1.0, self.w + 2, self.h + 2))

            handle_pen = QPen(QColor("#0284c7"), 1.2)
            handle_brush = QBrush(QColor("#ffffff"))
            painter.setPen(handle_pen)
            painter.setBrush(handle_brush)
            bounds = self.imageRect()
            for h in HANDLES:
                painter.drawRect(h.rect(bounds))

        painter.restore()

    def _get_handle_at(self, pos: QPointF) -> Optional[str]:
        if not self.isSelected():
            return None
        bounds = self.imageRect()
        for h in HANDLES:
            if h.rect(bounds).contains(pos):
                return h.name
        return None

    def hoverMoveEvent(self, event):
        h_name = self._get_handle_at(event.pos())
        if h_name:
            for h in HANDLES:
                if h.name == h_name:
                    self.setCursor(h.cursor_shape)
                    return
        elif self.imageRect().contains(event.pos()):
            self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.tab_doc:
            page_idx = self.record.get("page", 0)
            page_positions = getattr(self.tab_doc, 'page_positions', {})
            if page_positions and page_idx in page_positions:
                p = page_positions[page_idx]
                min_x = p.get('left', 0.0)
                max_x = min_x + max(0.0, p.get('width', 0.0) - self.w)
                min_y = p.get('top', 0.0)
                max_y = min_y + max(0.0, p.get('height', 0.0) - self.h)
                clamped_x = max(min_x, min(value.x(), max_x))
                clamped_y = max(min_y, min(value.y(), max_y))
                return QPointF(clamped_x, clamped_y)
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            h_name = self._get_handle_at(event.pos())
            if h_name:
                self._active_handle = h_name
                self._drag_start_pos = event.scenePos()
                self._drag_start_bounds = QRectF(self.pos().x(), self.pos().y(), self.w, self.h)
                event.accept()
                return
            elif self.imageRect().contains(event.pos()):
                self._is_moving = True
                self._drag_move_start_scene = event.scenePos()
                self._item_start_pos = self.pos()
                self.setSelected(True)
                self.setFocus()
                event.accept()
                return
        super().mousePressEvent(event)
        self.setFocus()

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_C:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_self()
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event):
        event.ignore()

    def mouseMoveEvent(self, event):
        if self._active_handle and self._drag_start_pos and self._drag_start_bounds:
            delta = event.scenePos() - self._drag_start_pos
            orig = self._drag_start_bounds

            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
            page_left = p_info.get('left', 0.0) if p_info else 0.0
            page_top = p_info.get('top', 0.0) if p_info else 0.0
            page_w = p_info.get('width', 10000.0) if p_info else 10000.0
            page_h = p_info.get('height', 10000.0) if p_info else 10000.0

            new_x = orig.x()
            new_y = orig.y()
            new_w = orig.width()
            new_h = orig.height()

            min_s = 20.0
            h = self._active_handle

            # En-boy oranı koruma: özellik ve Shift tuşu ile dinamik kontrol
            keep_aspect = self.keep_aspect_ratio and not bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)

            if keep_aspect:
                if "r" in h:
                    new_w = max(min_s, orig.width() + delta.x())
                    if self.aspect_ratio > 0:
                        new_h = new_w / self.aspect_ratio
                elif "l" in h:
                    diff = min(orig.width() - min_s, delta.x())
                    new_x = orig.x() + diff
                    new_w = orig.width() - diff
                    if self.aspect_ratio > 0:
                        new_h = new_w / self.aspect_ratio

                if "b" in h and not ("r" in h):
                    new_h = max(min_s, orig.height() + delta.y())
                    if self.aspect_ratio > 0:
                        new_w = new_h * self.aspect_ratio
                elif "t" in h and not ("l" in h):
                    diff = min(orig.height() - min_s, delta.y())
                    new_y = orig.y() + diff
                    new_h = orig.height() - diff
                    if self.aspect_ratio > 0:
                        new_w = new_h * self.aspect_ratio
            else:
                # Serbest boyutlandırma: Genişlik ve yükseklik birbirinden bağımsız değiştirilebilir
                if "r" in h:
                    new_w = max(min_s, orig.width() + delta.x())
                elif "l" in h:
                    diff = min(orig.width() - min_s, delta.x())
                    new_x = orig.x() + diff
                    new_w = orig.width() - diff

                if "b" in h:
                    new_h = max(min_s, orig.height() + delta.y())
                elif "t" in h:
                    diff = min(orig.height() - min_s, delta.y())
                    new_y = orig.y() + diff
                    new_h = orig.height() - diff

                if new_h > 0:
                    self.aspect_ratio = new_w / new_h

            # Belge ve sayfa sınırları kontrolü
            page_positions = getattr(self.tab_doc, 'page_positions', {}) if self.tab_doc else {}
            if page_positions:
                margin = 250.0
                min_x = min(p.get('left', 0.0) for p in page_positions.values()) - margin
                max_x = max(p.get('right', p.get('left', 0.0) + p.get('width', 0.0)) for p in page_positions.values()) + margin
                min_y = min(p.get('top', 0.0) for p in page_positions.values()) - margin
                max_y = max(p.get('bottom', p.get('top', 0.0) + p.get('height', 0.0)) for p in page_positions.values()) + margin
            else:
                min_x, max_x, min_y, max_y = -500.0, 50000.0, -500.0, 50000.0

            new_x = max(min_x, min(new_x, max_x - min_s))
            new_y = max(min_y, min(new_y, max_y - min_s))
            new_w = max(min_s, min(new_w, max_x - new_x))
            new_h = max(min_s, min(new_h, max_y - new_y))

            if self.tab_doc and hasattr(self.tab_doc, 'compute_smart_snap_resize') and not keep_aspect:
                new_x, new_y, new_w, new_h, guides = self.tab_doc.compute_smart_snap_resize(
                    ignore_item=self,
                    handle=h,
                    cand_x=new_x,
                    cand_y=new_y,
                    cand_w=new_w,
                    cand_h=new_h,
                    orig_bounds=orig,
                    page_idx=self.record.get("page", 0),
                    min_w=min_s,
                    min_h=min_s,
                    snap_to_grid=True
                )
                if hasattr(self.tab_doc, 'show_alignment_guides'):
                    self.tab_doc.show_alignment_guides(guides)

            self.prepareGeometryChange()
            self.setPos(new_x, new_y)
            self.w = max(min_s, new_w)
            self.h = max(min_s, new_h)
            self.update()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            event.accept()
            return
        elif getattr(self, '_is_moving', False) and hasattr(self, '_drag_move_start_scene') and self._drag_move_start_scene is not None:
            page_idx = self.record.get("page", 0)
            if self.tab_doc and hasattr(self.tab_doc, 'auto_scroll_during_drag'):
                self.tab_doc.auto_scroll_during_drag(event.scenePos(), page_idx=page_idx)
            delta = event.scenePos() - self._drag_move_start_scene
            raw_pos = self._item_start_pos + delta

            # Yalnızca eklenen sayfa sınırları içerisinde kalması için sınırla
            page_positions = getattr(self.tab_doc, 'page_positions', {}) if self.tab_doc else {}
            if page_positions and page_idx in page_positions:
                p = page_positions[page_idx]
                min_x = p.get('left', 0.0)
                max_x = min_x + max(0.0, p.get('width', 0.0) - self.w)
                min_y = p.get('top', 0.0)
                max_y = min_y + max(0.0, p.get('height', 0.0) - self.h)
                raw_pos = QPointF(max(min_x, min(raw_pos.x(), max_x)), max(min_y, min(raw_pos.y(), max_y)))

            if self.tab_doc and hasattr(self.tab_doc, 'compute_smart_snap'):
                new_pos, guides = self.tab_doc.compute_smart_snap(
                    ignore_item=self,
                    raw_pos=raw_pos,
                    w=self.w,
                    h=self.h,
                    page_idx=page_idx,
                    snap_to_grid=True
                )
                if page_positions and page_idx in page_positions:
                    p = page_positions[page_idx]
                    min_x = p.get('left', 0.0)
                    max_x = min_x + max(0.0, p.get('width', 0.0) - self.w)
                    min_y = p.get('top', 0.0)
                    max_y = min_y + max(0.0, p.get('height', 0.0) - self.h)
                    new_pos = QPointF(max(min_x, min(new_pos.x(), max_x)), max(min_y, min(new_pos.y(), max_y)))
                self.setPos(new_pos)
                if hasattr(self.tab_doc, 'show_alignment_guides'):
                    self.tab_doc.show_alignment_guides(guides)
            else:
                self.setPos(raw_pos)

            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(page_idx)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if getattr(self, '_is_moving', False):
            self._is_moving = False
            self._drag_move_start_scene = None
            if self.tab_doc and hasattr(self.tab_doc, 'clear_alignment_guides'):
                self.tab_doc.clear_alignment_guides()

            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page", 0))
            event.accept()
            return
        if self._active_handle:
            self._active_handle = None
            self._drag_start_pos = None
            self._drag_start_bounds = None
            if self.tab_doc and hasattr(self.tab_doc, 'clear_alignment_guides'):
                self.tab_doc.clear_alignment_guides()
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
            event.accept()
            return
        super().mouseReleaseEvent(event)
        self._sync_record()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def contextMenuEvent(self, event):
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu { background-color: #1e1e24; color: #ffffff; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #2563eb; }
        """)
        act_aspect = menu.addAction(LanguageManager.tr("keep_aspect_ratio", default=LanguageManager.tr("watermark_lock_ratio")))
        act_aspect.setCheckable(True)
        act_aspect.setChecked(self.keep_aspect_ratio)

        menu.addSeparator()
        act_grid = menu.addAction(AuraIconFactory.icon_all_grid(), LanguageManager.tr("align_to_grid", default="Grid'e Hizala"))
        act_reset = menu.addAction(AuraIconFactory.icon_refresh(), LanguageManager.tr("reset_size", default=LanguageManager.tr("reset_size")))
        menu.addSeparator()
        act_copy = menu.addAction(AuraIconFactory.icon_copy(), LanguageManager.tr("ui_copy_item") + shortcut_label(" (Ctrl+C)"))
        menu.addSeparator()
        act_del = menu.addAction(AuraIconFactory.icon_trash("#ef4444"), LanguageManager.tr("content_btn_delete_img", default=LanguageManager.tr("ui_gorseli_sil")))

        action = menu.exec(event.screenPos())
        if action == act_aspect:
            self.keep_aspect_ratio = act_aspect.isChecked()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
        elif action == act_grid:
            if self.tab_doc and hasattr(self.tab_doc, 'snap_item_to_grid'):
                self.tab_doc.snap_item_to_grid(self, self.record.get("page", 0))
        elif action == act_reset:
            if not self.pixmap.isNull():
                self.prepareGeometryChange()
                dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
                p_info = self.tab_doc.page_positions.get(self.record.get("page", 0)) if self.tab_doc else None
                page_left = p_info.get('left', 0.0) if p_info else 0.0
                page_top = p_info.get('top', 0.0) if p_info else 0.0
                page_w = p_info.get('width', 10000.0) if p_info else 10000.0
                page_h = p_info.get('height', 10000.0) if p_info else 10000.0

                if self.pixmap.height() > 0:
                    self.aspect_ratio = self.pixmap.width() / self.pixmap.height()

                init_w = float(self.record.get("init_pdf_w", 0.0))
                init_h = float(self.record.get("init_pdf_h", 0.0))
                if init_w > 10.0 and init_h > 10.0:
                    target_w = init_w * dpi
                    target_h = init_h * dpi
                else:
                    max_w = min(float(self.pixmap.width()) * 0.75, (page_w / dpi) - 40.0, 320.0)
                    target_w = max_w * dpi
                    target_h = target_w / max(0.01, self.aspect_ratio)

                target_w = min(target_w, page_w)
                target_h = min(target_h, page_h)
                cur_x = self.pos().x()
                cur_y = self.pos().y()
                clamped_x = max(page_left, min(cur_x, page_left + max(0.0, page_w - target_w)))
                clamped_y = max(page_top, min(cur_y, page_top + max(0.0, page_h - target_h)))
                self.setPos(clamped_x, clamped_y)
                self.w = target_w
                self.h = target_h
                self._sync_record()
                self.update()
                if hasattr(self.tab_doc, 'notify_drawings_changed'):
                    self.tab_doc.notify_drawings_changed(self.record.get("page"))
        elif action == act_copy:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
        elif action == act_del:
            self.delete_self()

    def _on_movie_frame(self, frame_no: int):
        if not getattr(self, 'movie', None):
            return
        try:
            if not self.scene():
                return
            cur = self.movie.currentPixmap()
            if not cur.isNull():
                self.pixmap = cur
                self.update()
        except Exception:
            pass

    def stop_movie(self):
        if getattr(self, 'movie', None):
            try:
                self.movie.stop()
                self.movie.frameChanged.disconnect(self._on_movie_frame)
            except Exception:
                pass
            try:
                self.movie.deleteLater()
            except Exception:
                pass
            self.movie = None
        if getattr(self, '_movie_buf', None):
            try:
                if self._movie_buf.isOpen():
                    self._movie_buf.close()
            except Exception:
                pass
            self._movie_buf = None
        self._movie_ba = None

    def delete_self(self):
        self.stop_movie()
        if self.tab_doc and self.record in self.tab_doc.drawings:
            self.tab_doc.drawings.remove(self.record)
            if self.scene():
                self.scene().removeItem(self)
            self.tab_doc.push_undo_action({"type": "erase", "deleted_items": [self.record]})
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def _sync_record(self):
        dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
        p_info = self.tab_doc.page_positions.get(self.record.get("page", 0)) if self.tab_doc else None
        page_left = p_info.get('left', 0.0) if p_info else 0.0
        page_top = p_info.get('top', 0.0) if p_info else 0.0
        page_pdf_w = (p_info['width'] / dpi) if p_info else 10000.0
        page_pdf_h = (p_info['height'] / dpi) if p_info else 10000.0

        pos = self.pos()
        item_w = min(self.w / dpi, page_pdf_w)
        item_h = min(self.h / dpi, page_pdf_h)
        item_x = max(0.0, min((pos.x() - page_left) / dpi, max(0.0, page_pdf_w - item_w)))
        item_y = max(0.0, min((pos.y() - page_top) / dpi, max(0.0, page_pdf_h - item_h)))

        self.record["x"] = item_x
        self.record["y"] = item_y
        self.record["w"] = item_w
        self.record["h"] = item_h
        self.record["keep_aspect"] = self.keep_aspect_ratio
        self.record["item_ref"] = self


AUDIO_CARD_W = 176.0
AUDIO_CARD_H = 40.0
AUDIO_CARD_MIN_W = 130.0
AUDIO_CARD_MIN_H = 38.0
_AUDIO_SURFACE = "#ffffff"
_AUDIO_EDGE = "#e2e8f0"
_AUDIO_EDGE_HOVER = "#94a3b8"
_AUDIO_INK = "#0f172a"
_AUDIO_MUTED = "#64748b"
_AUDIO_TRACK = "#cbd5e1"
_AUDIO_ACTIVE = "#4f46e5"


def format_audio_time(seconds: float) -> str:
    total = int(max(0.0, seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


def audio_card_layout(w: float, h: float, time_text: str = "00:00") -> Dict[str, QRectF]:
    """Kartın oynat düğmesi, başlık, ses izi ve süre alanlarını sahne biriminde hesaplar."""
    btn_d = max(22.0, min(h - 14.0, 40.0))
    btn_x = min(10.0, (h - btn_d) / 2.0 + 2.0)
    button = QRectF(btn_x, (h - btn_d) / 2.0, btn_d, btn_d)

    left = button.right() + 10.0
    right = w - 12.0
    font = QFont(ui_font_family())
    font.setPixelSize(10)
    time_w = QFontMetricsF(font).horizontalAdvance(time_text) + 1.0

    if h >= 54.0:
        center = h / 2.0
        title = QRectF(left, center - 17.0, max(0.0, right - left), 16.0)
        row = QRectF(left, center + 2.0, max(0.0, right - left), 14.0)
    else:
        title = QRectF()
        row_h = min(h - 16.0, 18.0)
        row = QRectF(left, (h - row_h) / 2.0, max(0.0, right - left), row_h)

    time_rect = QRectF(row.right() - time_w, row.top(), time_w, row.height())
    wave = QRectF(row.left(), row.top(), max(0.0, row.width() - time_w - 8.0), row.height())
    return {"button": button, "title": title, "wave": wave, "time": time_rect}


def paint_audio_card(painter: QPainter, w: float, h: float, title: str, time_text: str,
                     peaks: Optional[List[float]] = None, progress: float = 0.0,
                     playing: bool = False, hovered: bool = False):
    """Sahnedeki kart ile PDF'e aktarılan kartın aynı görünmesi için ortak çizim."""
    rects = audio_card_layout(w, h, time_text)
    card = QRectF(0.75, 0.75, w - 1.5, h - 1.5)
    radius = min(14.0, h / 2.0)
    painter.setPen(QPen(QColor(_AUDIO_EDGE_HOVER if hovered else _AUDIO_EDGE), 1.0))
    painter.setBrush(QColor(_AUDIO_SURFACE))
    painter.drawRoundedRect(card, radius, radius)

    btn = rects["button"]
    accent = QColor(_AUDIO_ACTIVE if playing else _AUDIO_INK)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    painter.drawEllipse(btn)
    painter.setBrush(QColor("#ffffff"))
    cx, cy = btn.center().x(), btn.center().y()
    s = btn.width() * 0.36
    if playing:
        bar_w = max(2.0, btn.width() * 0.11)
        bar_h = btn.height() * 0.40
        painter.drawRoundedRect(QRectF(cx - bar_w * 1.4, cy - bar_h / 2.0, bar_w, bar_h), 1.0, 1.0)
        painter.drawRoundedRect(QRectF(cx + bar_w * 0.4, cy - bar_h / 2.0, bar_w, bar_h), 1.0, 1.0)
    else:
        tri = QPainterPath()
        tri.moveTo(cx - s * 0.42, cy - s * 0.72)
        tri.lineTo(cx + s * 0.78, cy)
        tri.lineTo(cx - s * 0.42, cy + s * 0.72)
        tri.closeSubpath()
        painter.drawPath(tri)

    if not rects["title"].isEmpty():
        font = QFont(ui_font_family(), weight=QFont.Weight.DemiBold)
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(QColor(_AUDIO_INK))
        elided = QFontMetricsF(font).elidedText(title, Qt.TextElideMode.ElideRight, rects["title"].width())
        painter.drawText(rects["title"], Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

    wave = rects["wave"]
    played = accent if playing or progress > 0.0 else QColor(_AUDIO_TRACK)
    rest = QColor(_AUDIO_TRACK)
    painter.setPen(Qt.PenStyle.NoPen)
    if peaks and wave.width() >= 16.0:
        pitch = 4.0
        bar = 2.4
        count = int(wave.width() // pitch)
        for i in range(count):
            level = peaks[int(i * len(peaks) / count)]
            half = max(1.2, level * wave.height() / 2.0)
            painter.setBrush(played if (i + 0.5) / count <= progress else QColor(_AUDIO_INK if progress <= 0.0 else _AUDIO_TRACK))
            painter.drawRoundedRect(QRectF(wave.left() + i * pitch, wave.center().y() - half, bar, half * 2.0), 1.2, 1.2)
    elif wave.width() >= 16.0:
        track = QRectF(wave.left(), wave.center().y() - 1.5, wave.width(), 3.0)
        painter.setBrush(rest)
        painter.drawRoundedRect(track, 1.5, 1.5)
        if progress > 0.0:
            painter.setBrush(played)
            filled = QRectF(track.left(), track.top(), track.width() * min(1.0, progress), track.height())
            painter.drawRoundedRect(filled, 1.5, 1.5)
            painter.drawEllipse(QPointF(filled.right(), track.center().y()), 4.0, 4.0)

    font = QFont(ui_font_family())
    font.setPixelSize(10)
    painter.setFont(font)
    painter.setPen(QColor(_AUDIO_MUTED))
    painter.drawText(rects["time"], Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, time_text)


class PDFAudioItem(QGraphicsItem):
    """
    PDF üzerine yerleştirilen sade, etkileşimli ve boyutlandırılabilir ses kartı.
    Oynat düğmesi sesi başlatır/duraklatır, ses izine tıklamak ileri-geri sarar.
    Köşelerden ve kenarlardan serbestçe boyutlandırılabilir.
    """
    _PLAYER: Optional[QMediaPlayer] = None
    _AUDIO_OUTPUT: Optional[QAudioOutput] = None
    _ACTIVE: Optional["PDFAudioItem"] = None

    def __init__(self, tab_doc, record: Dict[str, Any]):
        super().__init__()
        self.tab_doc = tab_doc
        self.record = record

        dpi = getattr(tab_doc, 'base_render_dpi', 1.5)
        self.w = max(AUDIO_CARD_MIN_W, float(record.get("w", AUDIO_CARD_W)) * dpi)
        self.h = max(AUDIO_CARD_MIN_H, float(record.get("h", AUDIO_CARD_H)) * dpi)
        self.title = str(record.get("title", "")) or LanguageManager.tr("audio_record_title")
        self.duration_sec = float(record.get("duration_sec", 0.0))
        self.audio_bytes = record.get("audio_bytes", b"")
        self.peaks: List[float] = list(record.get("waveform") or [])
        self.is_playing = False
        self.position_ms = 0
        self.media_ms = 0
        self._hovered = False
        self._temp_file_path: Optional[str] = None

        # Boyutlandırma durumu
        self._active_handle: Optional[str] = None
        self._drag_start_pos: Optional[QPointF] = None
        self._drag_start_bounds: Optional[QRectF] = None

        self.setZValue(15)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, True)
        self.setAcceptHoverEvents(True)
        self.setToolTip(self.title)

    def boundingRect(self) -> QRectF:
        pad = 8.0
        return QRectF(-pad, -pad, self.w + pad * 2, self.h + pad * 2)

    def cardRect(self) -> QRectF:
        return QRectF(0, 0, self.w, self.h)

    def _time_text(self) -> str:
        if self.position_ms > 0:
            return format_audio_time(self.position_ms / 1000.0)
        if self.duration_sec > 0:
            return format_audio_time(self.duration_sec)
        return LanguageManager.tr("audio_file_label")

    def _progress(self) -> float:
        total_ms = self.media_ms or int(self.duration_sec * 1000)
        return min(1.0, self.position_ms / total_ms) if total_ms > 0 else 0.0

    def play_button_rect(self) -> QRectF:
        return audio_card_layout(self.w, self.h, self._time_text())["button"]

    def wave_rect(self) -> QRectF:
        return audio_card_layout(self.w, self.h, self._time_text())["wave"]

    def _can_seek_at(self, pos: QPointF) -> bool:
        return PDFAudioItem._ACTIVE is self and self.wave_rect().contains(pos)

    def _get_handle_at(self, pos: QPointF) -> Optional[str]:
        if not self.isSelected():
            return None
        bounds = self.cardRect()
        for h in HANDLES:
            if h.rect(bounds).contains(pos):
                return h.name
        return None

    def hoverMoveEvent(self, event):
        h_name = self._get_handle_at(event.pos())
        if h_name:
            for h in HANDLES:
                if h.name == h_name:
                    self.setCursor(h.cursor_shape)
                    return
        elif self.play_button_rect().contains(event.pos()) or self._can_seek_at(event.pos()):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        elif self.cardRect().contains(event.pos()):
            self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)

    def hoverEnterEvent(self, event):
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        paint_audio_card(painter, self.w, self.h, self.title, self._time_text(), self.peaks,
                         self._progress(), self.is_playing, self._hovered)

        # Seçim ve boyutlandırma tutamaçları
        if self.isSelected():
            sel_pen = QPen(QColor("#38bdf8"), 1.8, Qt.PenStyle.DashLine)
            painter.setPen(sel_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(self.cardRect().adjusted(-2, -2, 2, 2), 10.0, 10.0)

            handle_pen = QPen(QColor("#0284c7"), 1.2)
            handle_brush = QBrush(QColor("#ffffff"))
            painter.setPen(handle_pen)
            painter.setBrush(handle_brush)
            bounds = self.cardRect()
            for h in HANDLES:
                painter.drawRect(h.rect(bounds))

        painter.restore()

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.tab_doc:
            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0))
            if p_info:
                page_left = p_info.get('left', 0.0)
                page_top = p_info['top']
                page_w = p_info['width']
                page_h = p_info['height']
                min_x = page_left
                max_x = page_left + max(0.0, page_w - self.w)
                min_y = page_top
                max_y = page_top + max(0.0, page_h - self.h)
                clamped_x = max(min_x, min(value.x(), max_x))
                clamped_y = max(min_y, min(value.y(), max_y))
                return QPointF(clamped_x, clamped_y)
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            h_name = self._get_handle_at(event.pos())
            if h_name:
                self._active_handle = h_name
                self._drag_start_pos = event.scenePos()
                self._drag_start_bounds = QRectF(self.pos().x(), self.pos().y(), self.w, self.h)
                event.accept()
                return

            if self.play_button_rect().contains(event.pos()):
                self.toggle_playback()
                event.accept()
                return

            if self._can_seek_at(event.pos()):
                self._seek_to(event.pos().x())
                event.accept()
                return
        super().mousePressEvent(event)
        self.setFocus()

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_C:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_self()
            event.accept()
            return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        if self._active_handle and self._drag_start_pos and self._drag_start_bounds:
            delta = event.scenePos() - self._drag_start_pos
            orig = self._drag_start_bounds

            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
            page_left = p_info.get('left', 0.0) if p_info else 0.0
            page_top = p_info.get('top', 0.0) if p_info else 0.0
            page_w = p_info.get('width', 10000.0) if p_info else 10000.0
            page_h = p_info.get('height', 10000.0) if p_info else 10000.0

            new_x = orig.x()
            new_y = orig.y()
            new_w = orig.width()
            new_h = orig.height()

            min_w = AUDIO_CARD_MIN_W
            min_h = AUDIO_CARD_MIN_H
            h = self._active_handle

            if "r" in h:
                new_w = max(min_w, orig.width() + delta.x())
            elif "l" in h:
                diff = min(orig.width() - min_w, delta.x())
                new_x = orig.x() + diff
                new_w = orig.width() - diff

            if "b" in h:
                new_h = max(min_h, orig.height() + delta.y())
            elif "t" in h:
                diff = min(orig.height() - min_h, delta.y())
                new_y = orig.y() + diff
                new_h = orig.height() - diff

            # PDF Sayfa sınırları dışına taşmayı engelle
            new_x = max(page_left, min(new_x, page_left + max(0.0, page_w - min_w)))
            new_y = max(page_top, min(new_y, page_top + max(0.0, page_h - min_h)))
            new_w = max(min_w, min(new_w, max(min_w, page_left + page_w - new_x)))
            new_h = max(min_h, min(new_h, max(min_h, page_top + page_h - new_y)))

            self.prepareGeometryChange()
            self.setPos(new_x, new_y)
            self.w = new_w
            self.h = new_h
            self.update()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._active_handle:
            self._active_handle = None
            self._drag_start_pos = None
            self._drag_start_bounds = None
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
            event.accept()
            return
        super().mouseReleaseEvent(event)
        self._sync_record()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    @classmethod
    def _active_item(cls) -> Optional["PDFAudioItem"]:
        """Silinmiş C++ nesnesine dokunmamak için etkin kartı doğrular."""
        item = cls._ACTIVE
        if item is None:
            return None
        try:
            item.scene()
            return item
        except RuntimeError:
            cls._ACTIVE = None
            return None

    @classmethod
    def _ensure_player(cls):
        if cls._PLAYER is not None:
            return
        cls._AUDIO_OUTPUT = QAudioOutput()
        cls._PLAYER = QMediaPlayer()
        cls._PLAYER.setAudioOutput(cls._AUDIO_OUTPUT)
        cls._PLAYER.positionChanged.connect(cls._on_player_position)
        cls._PLAYER.durationChanged.connect(cls._on_player_duration)
        cls._PLAYER.playbackStateChanged.connect(cls._on_player_state)
        cls._PLAYER.mediaStatusChanged.connect(cls._on_player_status)

    @classmethod
    def _on_player_position(cls, position_ms: int):
        item = cls._active_item()
        if item:
            item.position_ms = position_ms
            item.update()

    @classmethod
    def _on_player_duration(cls, duration_ms: int):
        item = cls._active_item()
        if item and duration_ms > 0:
            item.media_ms = duration_ms
            if item.duration_sec <= 0:
                item.duration_sec = duration_ms / 1000.0
                item.record["duration_sec"] = item.duration_sec
            item.update()

    @classmethod
    def _on_player_state(cls, state):
        item = cls._active_item()
        if item:
            item.is_playing = state == QMediaPlayer.PlaybackState.PlayingState
            if state == QMediaPlayer.PlaybackState.StoppedState:
                item.position_ms = 0
            item.update()

    @classmethod
    def _on_player_status(cls, status):
        item = cls._active_item()
        if item and status in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
            item.is_playing = False
            item.position_ms = 0
            item.update()

    def _seek_to(self, x: float):
        wave = self.wave_rect()
        total_ms = self.media_ms or int(self.duration_sec * 1000)
        if total_ms > 0 and wave.width() > 0 and PDFAudioItem._PLAYER:
            PDFAudioItem._PLAYER.setPosition(int(total_ms * max(0.0, min(1.0, (x - wave.left()) / wave.width()))))

    def toggle_playback(self):
        if not self.audio_bytes:
            return

        cls = PDFAudioItem
        cls._ensure_player()
        if self.is_playing:
            cls._PLAYER.pause()
            return

        if cls._active_item() is self and cls._PLAYER.playbackState() == QMediaPlayer.PlaybackState.PausedState:
            cls._PLAYER.play()
            return

        previous = cls._active_item()
        if previous is not None:
            cls._PLAYER.stop()
            previous.is_playing = False
            previous.position_ms = 0
            previous.update()

        try:
            if not self._temp_file_path or not os.path.exists(self._temp_file_path):
                ext = self.record.get("format", "wav")
                tf = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
                tf.write(self.audio_bytes)
                tf.close()
                self._temp_file_path = tf.name

            cls._ACTIVE = self
            cls._PLAYER.setSource(QUrl.fromLocalFile(self._temp_file_path))
            cls._AUDIO_OUTPUT.setVolume(1.0)
            cls._PLAYER.play()
            self.is_playing = True
            self.update()
        except Exception as e:
            print(f"Playback error: {e}")

    def contextMenuEvent(self, event):
        pal = get_theme_palette()
        menu = QMenu()
        menu.setStyleSheet(f"""
            QMenu {{ background-color: {pal['bg']}; color: {pal['text']}; border: 1px solid {pal['border']}; border-radius: 6px; padding: 4px; }}
            QMenu::item {{ padding: 6px 20px; border-radius: 4px; }}
            QMenu::item:selected {{ background-color: {pal['card']}; color: {pal['accent']}; }}
        """)
        act_play = menu.addAction(LanguageManager.tr("audio_item_pause" if self.is_playing else "audio_item_play"))
        act_reset = menu.addAction(LanguageManager.tr("ui_varsayilan_boyuta_don_180x48"))
        menu.addSeparator()
        act_copy = menu.addAction(AuraIconFactory.icon_copy(), LanguageManager.tr("ui_copy_item") + shortcut_label(" (Ctrl+C)"))
        menu.addSeparator()
        act_del = menu.addAction(LanguageManager.tr("ui_ses_kaydini_sil"))

        action = menu.exec(event.screenPos())
        if action == act_play:
            self.toggle_playback()
        elif action == act_reset:
            self.prepareGeometryChange()
            dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
            page_left = p_info.get('left', 0.0) if p_info else 0.0
            page_top = p_info.get('top', 0.0) if p_info else 0.0
            page_w = p_info.get('width', 10000.0) if p_info else 10000.0
            page_h = p_info.get('height', 10000.0) if p_info else 10000.0

            target_w = min(AUDIO_CARD_W * dpi, page_w)
            target_h = min(AUDIO_CARD_H * dpi, page_h)
            cur_x = self.pos().x()
            cur_y = self.pos().y()
            clamped_x = max(page_left, min(cur_x, page_left + max(0.0, page_w - target_w)))
            clamped_y = max(page_top, min(cur_y, page_top + max(0.0, page_h - target_h)))
            self.setPos(clamped_x, clamped_y)
            self.w = target_w
            self.h = target_h
            self._sync_record()
            self.update()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
        elif action == act_copy:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
        elif action == act_del:
            self.delete_self()

    def delete_self(self):
        if PDFAudioItem._active_item() is self:
            PDFAudioItem._PLAYER.stop()
            PDFAudioItem._ACTIVE = None
            self.is_playing = False
        if self.tab_doc and self.record in self.tab_doc.drawings:
            self.tab_doc.drawings.remove(self.record)
            if self.scene():
                self.scene().removeItem(self)
            self.tab_doc.push_undo_action({"type": "erase", "deleted_items": [self.record]})
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def _sync_record(self):
        dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
        p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
        page_left = p_info.get('left', 0.0) if p_info else 0.0
        page_top = p_info.get('top', 0.0) if p_info else 0.0
        page_pdf_w = (p_info['width'] / dpi) if p_info else 10000.0
        page_pdf_h = (p_info['height'] / dpi) if p_info else 10000.0

        pos = self.pos()
        item_w = min(self.w / dpi, page_pdf_w)
        item_h = min(self.h / dpi, page_pdf_h)
        item_x = max(0.0, min((pos.x() - page_left) / dpi, max(0.0, page_pdf_w - item_w)))
        item_y = max(0.0, min((pos.y() - page_top) / dpi, max(0.0, page_pdf_h - item_h)))

        self.record["x"] = item_x
        self.record["y"] = item_y
        self.record["w"] = item_w
        self.record["h"] = item_h
        self.record["item_ref"] = self


class InternalVideoPlayerDialog(QDialog):
    """
    Belgeye eklenmiş videoları doğrudan uygulama içinde oynatan modern dahili video oynatıcı.
    Oynat/Duraklat, ilerleme arama çubuğu, ses seviyesi ve tam ekran kontrolleri sunar.
    """
    def __init__(self, video_url_or_path: str, title: str = "Video Oynatıcı", parent=None):
        super().__init__(parent)
        self.setWindowTitle(LanguageManager.tr("ui_video_oynatici", title=title))
        self.resize(720, 520)
        self.setMinimumSize(480, 360)
        self.setStyleSheet("""
            QDialog {
                background-color: #0b0f19;
                color: #f8fafc;
            }
            QPushButton {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #334155;
                border-color: #38bdf8;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background: #1e293b;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #0284c7;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #38bdf8;
                width: 14px;
                margin-top: -4px;
                margin-bottom: -4px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #7dd3fc;
            }
        """)

        self.video_url_or_path = video_url_or_path
        self.title_text = title

        # Multimedya oynatıcı ve ses çıkışı
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Video Ekranı
        self.video_widget = QVideoWidget(self)
        self.video_widget.setStyleSheet("background-color: #000000; border-radius: 8px; border: 1px solid #1e293b;")
        self.player.setVideoOutput(self.video_widget)
        layout.addWidget(self.video_widget, 1)

        # İlerleme (Seek) Çubuğu ve Süre
        progress_box = QHBoxLayout()
        progress_box.setSpacing(8)

        self.lbl_current_time = QLabel("00:00")
        self.lbl_current_time.setStyleSheet("color: #94a3b8; font-size: 11px; font-family: monospace;")
        progress_box.addWidget(self.lbl_current_time)

        self.slider_progress = QSlider(Qt.Orientation.Horizontal)
        self.slider_progress.setRange(0, 0)
        self.slider_progress.sliderMoved.connect(self._set_position)
        progress_box.addWidget(self.slider_progress, 1)

        self.lbl_total_time = QLabel("00:00")
        self.lbl_total_time.setStyleSheet("color: #94a3b8; font-size: 11px; font-family: monospace;")
        progress_box.addWidget(self.lbl_total_time)
        layout.addLayout(progress_box)

        # Kontrol Butonları Çubuğu
        ctrl_layout = QHBoxLayout()
        ctrl_layout.setSpacing(8)

        self.btn_play_pause = QPushButton("▶ Oynat")
        self.btn_play_pause.setStyleSheet("background-color: #0284c7; color: #ffffff; min-width: 80px;")
        self.btn_play_pause.clicked.connect(self._toggle_play_pause)
        ctrl_layout.addWidget(self.btn_play_pause)

        self.btn_stop = QPushButton("⏹ Durdur")
        self.btn_stop.clicked.connect(self._stop_video)
        ctrl_layout.addWidget(self.btn_stop)

        ctrl_layout.addSpacing(10)

        # Ses Seviyesi Kontrolleri
        self.btn_mute = QPushButton("🔊")
        self.btn_mute.setFixedWidth(36)
        self.btn_mute.clicked.connect(self._toggle_mute)
        ctrl_layout.addWidget(self.btn_mute)

        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(80)
        self.audio_output.setVolume(0.8)
        self.slider_volume.setFixedWidth(100)
        self.slider_volume.valueChanged.connect(self._set_volume)
        ctrl_layout.addWidget(self.slider_volume)

        ctrl_layout.addStretch()

        # Harici Tarayıcı / Oynatıcı Butonu
        self.btn_external = QPushButton(LanguageManager.tr("ui_harici_tarayicida_ac"))
        self.btn_external.setStyleSheet("background-color: transparent; color: #38bdf8; border: 1px solid #0284c7; font-size: 11px;")
        self.btn_external.clicked.connect(self._open_external)
        ctrl_layout.addWidget(self.btn_external)

        self.btn_fullscreen = QPushButton("⛶ Tam Ekran")
        self.btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        ctrl_layout.addWidget(self.btn_fullscreen)

        layout.addLayout(ctrl_layout)

        # Sinyal bağlantıları
        self.player.positionChanged.connect(self._position_changed)
        self.player.durationChanged.connect(self._duration_changed)
        self.player.playbackStateChanged.connect(self._playback_state_changed)
        self.player.errorOccurred.connect(self._on_player_error)

        # Videoyu yükle ve başlat
        self._load_and_play()

    def _load_and_play(self):
        if not self.video_url_or_path:
            return
        if os.path.exists(self.video_url_or_path):
            self.player.setSource(QUrl.fromLocalFile(self.video_url_or_path))
        else:
            self.player.setSource(QUrl(self.video_url_or_path))
        self.player.play()

    def _toggle_play_pause(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _stop_video(self):
        self.player.stop()

    def _toggle_mute(self):
        is_muted = self.audio_output.isMuted()
        self.audio_output.setMuted(not is_muted)
        self.btn_mute.setText("🔇" if not is_muted else "🔊")

    def _set_volume(self, val: int):
        vol = max(0.0, min(1.0, float(val) / 100.0))
        self.audio_output.setVolume(vol)
        if self.audio_output.isMuted():
            self.audio_output.setMuted(False)
            self.btn_mute.setText("🔊")

    def _set_position(self, position: int):
        self.player.setPosition(position)

    def _position_changed(self, position: int):
        if not self.slider_progress.isSliderDown():
            self.slider_progress.setValue(position)
        self.lbl_current_time.setText(self._format_time(position))

    def _duration_changed(self, duration: int):
        self.slider_progress.setRange(0, duration)
        self.lbl_total_time.setText(self._format_time(duration))

    def _playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.btn_play_pause.setText("⏸ Duraklat")
            self.btn_play_pause.setStyleSheet("background-color: #ea580c; color: #ffffff; min-width: 80px;")
        else:
            self.btn_play_pause.setText("▶ Oynat")
            self.btn_play_pause.setStyleSheet("background-color: #0284c7; color: #ffffff; min-width: 80px;")

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.btn_fullscreen.setText("⛶ Tam Ekran")
        else:
            self.showFullScreen()
            self.btn_fullscreen.setText(LanguageManager.tr("ui_normale_don"))

    def _open_external(self):
        import webbrowser
        try:
            if self.video_url_or_path.startswith("http://") or self.video_url_or_path.startswith("https://"):
                webbrowser.open(self.video_url_or_path)
            elif os.path.exists(self.video_url_or_path):
                # Açılamazsa bildir (ilişkili uygulama yoksa openUrl False döner)
                if not QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self.video_url_or_path))):
                    raise OSError(self.video_url_or_path)
        except Exception as e:
            QMessageBox.warning(self, LanguageManager.tr("error"), LanguageManager.tr("ui_harici_oynatici_acilamadi", e=e))

    def _on_player_error(self, error, error_string):
        if error != QMediaPlayer.Error.NoError:
            self.btn_external.setText(LanguageManager.tr("ui_tarayicida_ac_onerilen"))
            self.btn_external.setStyleSheet("background-color: #dc2626; color: #ffffff; font-weight: bold; font-size: 11px;")

    def _format_time(self, ms: int) -> str:
        secs = ms // 1000
        mins = secs // 60
        secs = secs % 60
        return f"{mins:02d}:{secs:02d}"

    def closeEvent(self, event):
        self.player.stop()
        super().closeEvent(event)


class PDFVideoItem(QGraphicsItem):
    """
    PDF üzerine yerleştirilen şık, modern ve boyutlandırılabilir video önizleme kartı.
    Tıklandığında veya çift tıklandığında dahili modern video oynatıcıda (QVideoWidget) oynatır.
    Tutamaçlarla serbestçe veya en-boy oranı korunarak boyutlandırılabilir.
    """
    _ACTIVE_PLAYER_DIALOG: Optional[InternalVideoPlayerDialog] = None

    def __init__(self, tab_doc, record: Dict[str, Any]):
        super().__init__()
        self.tab_doc = tab_doc
        self.record = record

        dpi = getattr(tab_doc, 'base_render_dpi', 1.5)
        self.w = max(120.0, float(record.get("w", 200.0)) * dpi)
        self.h = max(70.0, float(record.get("h", 120.0)) * dpi)
        self.video_url = str(record.get("video_url", ""))
        self.title = str(record.get("title", "Video"))
        self.keep_aspect_ratio = bool(record.get("keep_aspect", True))
        self.aspect_ratio = self.w / max(1.0, self.h)

        self.thumbnail_pixmap = QPixmap()
        thumb_bytes = record.get("thumbnail_bytes")
        if thumb_bytes:
            img = QImage()
            img.loadFromData(thumb_bytes)
            self.thumbnail_pixmap = QPixmap.fromImage(img)

        # Boyutlandırma durumu
        self._active_handle: Optional[str] = None
        self._drag_start_pos: Optional[QPointF] = None
        self._drag_start_bounds: Optional[QRectF] = None

        self.setZValue(15)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, True)
        self.setAcceptHoverEvents(True)

    def boundingRect(self) -> QRectF:
        pad = 8.0
        return QRectF(-pad, -pad, self.w + pad * 2, self.h + pad * 2)

    def cardRect(self) -> QRectF:
        return QRectF(0, 0, self.w, self.h)

    def play_button_center(self) -> QPointF:
        return QPointF(self.w / 2.0, self.h / 2.0)

    def _get_handle_at(self, pos: QPointF) -> Optional[str]:
        if not self.isSelected():
            return None
        bounds = self.cardRect()
        for h in HANDLES:
            if h.rect(bounds).contains(pos):
                return h.name
        return None

    def hoverMoveEvent(self, event):
        h_name = self._get_handle_at(event.pos())
        if h_name:
            for h in HANDLES:
                if h.name == h_name:
                    self.setCursor(h.cursor_shape)
                    return
        else:
            cx = self.w / 2.0
            cy = self.h / 2.0
            dist = math.hypot(event.pos().x() - cx, event.pos().y() - cy)
            if dist <= 26.0:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            elif self.cardRect().contains(event.pos()):
                self.setCursor(Qt.CursorShape.SizeAllCursor if self.isSelected() else Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # Kart arkaplanı ve kapak resmi
        clip_path = QPainterPath()
        clip_path.addRoundedRect(self.cardRect(), 8.0, 8.0)
        painter.setClipPath(clip_path)

        if not self.thumbnail_pixmap.isNull():
            painter.drawPixmap(self.cardRect().toRect(), self.thumbnail_pixmap)
        else:
            grad = QLinearGradient(0, 0, self.w, self.h)
            grad.setColorAt(0.0, QColor("#18181b"))
            grad.setColorAt(1.0, QColor("#09090b"))
            painter.fillRect(self.cardRect(), grad)

        # Koyu film efekti katmanı
        painter.fillRect(self.cardRect(), QColor(0, 0, 0, 70))

        # Ortada büyük Play butonu
        cx = self.w / 2.0
        cy = self.h / 2.0
        btn_r = min(26.0, max(16.0, min(self.w, self.h) * 0.22))
        painter.setPen(QPen(QColor(255, 255, 255, 200), 1.5))
        painter.setBrush(QBrush(QColor(0, 0, 0, 160)))
        painter.drawEllipse(QPointF(cx, cy), btn_r, btn_r)

        # Play üçgeni
        tri = QPainterPath()
        tri_size = btn_r * 0.45
        tri.moveTo(cx - tri_size * 0.5, cy - tri_size * 0.8)
        tri.lineTo(cx + tri_size * 0.8, cy)
        tri.lineTo(cx - tri_size * 0.5, cy + tri_size * 0.8)
        tri.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#38bdf8")))
        painter.drawPath(tri)

        # Alt başlık bandı
        painter.setClipRect(self.cardRect())
        banner_h = min(26.0, max(18.0, self.h * 0.24))
        banner_rect = QRectF(0, self.h - banner_h, self.w, banner_h)
        painter.fillRect(banner_rect, QColor(15, 23, 42, 220))

        title_font = QFont("Arial", 9, QFont.Weight.Bold)
        fm = QFontMetrics(title_font)
        elided_title = fm.elidedText(self.title, Qt.TextElideMode.ElideRight, int(self.w - 16))
        painter.setPen(QColor("#f8fafc"))
        painter.setFont(title_font)
        painter.drawText(banner_rect.adjusted(8, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided_title)

        painter.restore()

        # Seçim ve boyutlandırma tutamaçları
        if self.isSelected():
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            sel_pen = QPen(QColor("#38bdf8"), 1.8, Qt.PenStyle.DashLine)
            painter.setPen(sel_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(self.cardRect().adjusted(-2, -2, 2, 2), 10.0, 10.0)

            handle_pen = QPen(QColor("#0284c7"), 1.2)
            handle_brush = QBrush(QColor("#ffffff"))
            painter.setPen(handle_pen)
            painter.setBrush(handle_brush)
            bounds = self.cardRect()
            for h in HANDLES:
                painter.drawRect(h.rect(bounds))
            painter.restore()

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.tab_doc:
            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0))
            if p_info:
                page_left = p_info.get('left', 0.0)
                page_top = p_info['top']
                page_w = p_info['width']
                page_h = p_info['height']
                min_x = page_left
                max_x = page_left + max(0.0, page_w - self.w)
                min_y = page_top
                max_y = page_top + max(0.0, page_h - self.h)
                clamped_x = max(min_x, min(value.x(), max_x))
                clamped_y = max(min_y, min(value.y(), max_y))
                return QPointF(clamped_x, clamped_y)
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            h_name = self._get_handle_at(event.pos())
            if h_name:
                self._active_handle = h_name
                self._drag_start_pos = event.scenePos()
                self._drag_start_bounds = QRectF(self.pos().x(), self.pos().y(), self.w, self.h)
                event.accept()
                return

            cx = self.w / 2.0
            cy = self.h / 2.0
            dist = math.hypot(event.pos().x() - cx, event.pos().y() - cy)
            if dist <= 26.0:
                self.play_internal_video()
                event.accept()
                return
        super().mousePressEvent(event)
        self.setFocus()

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_C:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_self()
            event.accept()
            return
        super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.play_internal_video()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        if self._active_handle and self._drag_start_pos and self._drag_start_bounds:
            delta = event.scenePos() - self._drag_start_pos
            orig = self._drag_start_bounds

            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
            page_left = p_info.get('left', 0.0) if p_info else 0.0
            page_top = p_info['top'] if p_info else 0.0
            page_w = p_info['width'] if p_info else 10000.0
            page_h = p_info['height'] if p_info else 10000.0

            new_x = orig.x()
            new_y = orig.y()
            new_w = orig.width()
            new_h = orig.height()

            min_w = 120.0
            min_h = 70.0
            h = self._active_handle

            keep_aspect = self.keep_aspect_ratio and not bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)

            if keep_aspect and self.aspect_ratio > 0:
                if "r" in h:
                    new_w = max(min_w, orig.width() + delta.x())
                    new_h = max(min_h, new_w / self.aspect_ratio)
                elif "l" in h:
                    diff = min(orig.width() - min_w, delta.x())
                    new_x = orig.x() + diff
                    new_w = orig.width() - diff
                    new_h = max(min_h, new_w / self.aspect_ratio)

                if "b" in h and not ("r" in h):
                    new_h = max(min_h, orig.height() + delta.y())
                    new_w = max(min_w, new_h * self.aspect_ratio)
                elif "t" in h and not ("l" in h):
                    diff = min(orig.height() - min_h, delta.y())
                    new_y = orig.y() + diff
                    new_h = orig.height() - diff
                    new_w = max(min_w, new_h * self.aspect_ratio)
            else:
                if "r" in h:
                    new_w = max(min_w, orig.width() + delta.x())
                elif "l" in h:
                    diff = min(orig.width() - min_w, delta.x())
                    new_x = orig.x() + diff
                    new_w = orig.width() - diff

                if "b" in h:
                    new_h = max(min_h, orig.height() + delta.y())
                elif "t" in h:
                    diff = min(orig.height() - min_h, delta.y())
                    new_y = orig.y() + diff
                    new_h = orig.height() - diff

                if new_h > 0:
                    self.aspect_ratio = new_w / new_h

            # PDF Sayfa sınırları dışına taşmayı engelle
            if new_x < page_left:
                excess = page_left - new_x
                new_x = page_left
                new_w = max(min_w, new_w - excess)
                if keep_aspect and self.aspect_ratio > 0:
                    new_h = new_w / self.aspect_ratio
            if new_y < page_top:
                excess = page_top - new_y
                new_y = page_top
                new_h = max(min_h, new_h - excess)
                if keep_aspect and self.aspect_ratio > 0:
                    new_w = new_h * self.aspect_ratio

            if keep_aspect and self.aspect_ratio > 0:
                if new_x + new_w > page_left + page_w:
                    new_w = max(min_w, page_left + page_w - new_x)
                    new_h = new_w / self.aspect_ratio
                if new_y + new_h > page_top + page_h:
                    new_h = max(min_h, page_top + page_h - new_y)
                    new_w = new_h * self.aspect_ratio
            else:
                new_w = max(min_w, min(new_w, max(min_w, page_left + page_w - new_x)))
                new_h = max(min_h, min(new_h, max(min_h, page_top + page_h - new_y)))

            new_x = max(page_left, min(new_x, page_left + max(0.0, page_w - min_w)))
            new_y = max(page_top, min(new_y, page_top + max(0.0, page_h - min_h)))

            self.prepareGeometryChange()
            self.setPos(new_x, new_y)
            self.w = max(min_w, new_w)
            self.h = max(min_h, new_h)
            self.update()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed_throttled'):
                self.tab_doc.notify_drawings_changed_throttled(self.record.get("page"))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._active_handle:
            self._active_handle = None
            self._drag_start_pos = None
            self._drag_start_bounds = None
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
            event.accept()
            return
        super().mouseReleaseEvent(event)
        self._sync_record()
        if hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def play_internal_video(self):
        """Videoyu doğrudan dahili modern video oynatıcı penceresinde açar."""
        if not self.video_url:
            return
        if PDFVideoItem._ACTIVE_PLAYER_DIALOG:
            try:
                PDFVideoItem._ACTIVE_PLAYER_DIALOG.close()
            except Exception:
                pass
        parent_widget = getattr(self.tab_doc, 'main_window', None)
        dlg = InternalVideoPlayerDialog(self.video_url, title=self.title, parent=parent_widget)
        PDFVideoItem._ACTIVE_PLAYER_DIALOG = dlg
        dlg.show()

    def open_video(self):
        """Harici oynatıcı veya tarayıcıda açar."""
        if not self.video_url:
            return
        import webbrowser
        try:
            if self.video_url.startswith("http://") or self.video_url.startswith("https://"):
                webbrowser.open(self.video_url)
            elif os.path.exists(self.video_url):
                # Açılamazsa bildir (ilişkili uygulama yoksa openUrl False döner)
                if not QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self.video_url))):
                    raise OSError(self.video_url)
        except Exception as e:
            print(f"Cannot open video: {e}")

    def contextMenuEvent(self, event):
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu { background-color: #1e1e24; color: #ffffff; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #2563eb; }
        """)
        act_internal = menu.addAction(LanguageManager.tr("ui_videoyu_dahili_oynat"))
        act_open = menu.addAction(LanguageManager.tr("ui_harici_oynaticida_tarayicida_ac"))
        menu.addSeparator()
        act_aspect = menu.addAction(LanguageManager.tr("watermark_lock_ratio"))
        act_aspect.setCheckable(True)
        act_aspect.setChecked(self.keep_aspect_ratio)
        act_reset = menu.addAction(LanguageManager.tr("ui_varsayilan_boyuta_don_200x120"))
        menu.addSeparator()
        act_copy = menu.addAction(AuraIconFactory.icon_copy(), LanguageManager.tr("ui_copy_item") + shortcut_label(" (Ctrl+C)"))
        menu.addSeparator()
        act_del = menu.addAction(LanguageManager.tr("ui_videoyu_sil"))

        action = menu.exec(event.screenPos())
        if action == act_internal:
            self.play_internal_video()
        elif action == act_open:
            self.open_video()
        elif action == act_aspect:
            self.keep_aspect_ratio = act_aspect.isChecked()
            self._sync_record()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
        elif action == act_reset:
            self.prepareGeometryChange()
            dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
            p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
            page_left = p_info.get('left', 0.0) if p_info else 0.0
            page_top = p_info.get('top', 0.0) if p_info else 0.0
            page_w = p_info.get('width', 10000.0) if p_info else 10000.0
            page_h = p_info.get('height', 10000.0) if p_info else 10000.0

            target_w = min(200.0 * dpi, page_w)
            target_h = min(120.0 * dpi, page_h)
            cur_x = self.pos().x()
            cur_y = self.pos().y()
            clamped_x = max(page_left, min(cur_x, page_left + max(0.0, page_w - target_w)))
            clamped_y = max(page_top, min(cur_y, page_top + max(0.0, page_h - target_h)))
            self.setPos(clamped_x, clamped_y)
            self.w = target_w
            self.h = target_h
            self.aspect_ratio = self.w / max(1.0, self.h)
            self._sync_record()
            self.update()
            if hasattr(self.tab_doc, 'notify_drawings_changed'):
                self.tab_doc.notify_drawings_changed(self.record.get("page"))
        elif action == act_copy:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
        elif action == act_del:
            self.delete_self()

    def delete_self(self):
        if self.tab_doc and self.record in self.tab_doc.drawings:
            self.tab_doc.drawings.remove(self.record)
            if self.scene():
                self.scene().removeItem(self)
            self.tab_doc.push_undo_action({"type": "erase", "deleted_items": [self.record]})
            self.tab_doc.notify_drawings_changed(self.record.get("page"))

    def _sync_record(self):
        dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
        p_info = getattr(self.tab_doc, 'page_positions', {}).get(self.record.get("page", 0)) if self.tab_doc else None
        page_left = p_info.get('left', 0.0) if p_info else 0.0
        page_top = p_info.get('top', 0.0) if p_info else 0.0
        page_pdf_w = (p_info['width'] / dpi) if p_info else 10000.0
        page_pdf_h = (p_info['height'] / dpi) if p_info else 10000.0

        pos = self.pos()
        item_w = min(self.w / dpi, page_pdf_w)
        item_h = min(self.h / dpi, page_pdf_h)
        item_x = max(0.0, min((pos.x() - page_left) / dpi, max(0.0, page_pdf_w - item_w)))
        item_y = max(0.0, min((pos.y() - page_top) / dpi, max(0.0, page_pdf_h - item_h)))

        self.record["x"] = item_x
        self.record["y"] = item_y
        self.record["w"] = item_w
        self.record["h"] = item_h
        self.record["keep_aspect"] = self.keep_aspect_ratio
        self.record["item_ref"] = self
