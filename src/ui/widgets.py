from typing import Optional
import ntpath
import os
import tempfile
import pymupdf as fitz
from PyQt6.QtWidgets import (QToolButton, QGraphicsTextItem, QGraphicsItem,
                             QDockWidget, QTabWidget, QListWidget, QListWidgetItem, 
                             QWidget, QLabel, QApplication, QAbstractItemView,
                             QFrame, QHBoxLayout, QVBoxLayout, QBoxLayout, QLineEdit, QMenu, QTreeWidget,
                             QTreeWidgetItem, QStackedWidget, QPushButton, QFileDialog,
                             QMessageBox, QInputDialog, QDialog, QGraphicsDropShadowEffect, QColorDialog,
                             QStyleOptionViewItem, QStyleOptionGraphicsItem)
from PyQt6.QtGui import (QColor, QPainter, QPixmap, QIcon, QFont, QImage,
                         QDesktopServices, QTextCursor, QTextCharFormat, QCursor, QBrush, QPainterPath, QPen, QLinearGradient, QIntValidator, QTextOption)
from PyQt6.QtCore import (Qt, QPoint, QPointF, QSize, QEvent, QRect, QRectF, QTimer, QUrl,
                          QEasingCurve, QPropertyAnimation, QSettings)
from src.core.i18n import LanguageManager
from src.core.hyperlink_detector import detect_hyperlink
from src.ui.icons import AuraIconFactory
from src.ui.dialog_theme import apply_dialog_theme, get_theme_palette, AuraInfoCard
from src.ui.ui_style import get_checked_tool_css
from PyQt6.QtWidgets import QStyle
from src.core.platform.fonts import ui_font_family
from src.core.platform.keys import shortcut_label
from src.core.platform.shell import open_path, reveal_in_file_manager

# --- 1.5. MODERN HYPERLINK BAĞLANTI DİYALOĞU ---
class AuraLinkInputDialog(QDialog):
    """
    Kullanıcının metin kutusuna veya seçili metne tıklanabilir web bağlantısı (hyperlink)
    eklemesini sağlayan tüm temalarla (8 tema) uyumlu, şık ve modern diyalog.
    """
    def __init__(self, parent=None, initial_text="", initial_url="", has_existing_link=False):
        super().__init__(parent)
        self.setWindowTitle(LanguageManager.tr("ui_baglanti_hyperlink_ayarlari"))
        self.setFixedWidth(460)
        self.initial_text = initial_text or ""
        self.remove_link = False
        self.setSizeGripEnabled(False)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        pal = get_theme_palette(parent)
        accent_color = pal.get("accent", "#38bdf8")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        # Başlık ve İkon
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        self.lbl_icon = QLabel(self)
        self.lbl_icon.setPixmap(AuraIconFactory.icon_link(accent_color).pixmap(22, 22))
        header_layout.addWidget(self.lbl_icon)

        self.lbl_header = QLabel(LanguageManager.tr("ui_metne_web_baglantisi_hyperlink_ekle"), self)
        self.lbl_header.setObjectName("AccentLabel")
        self.lbl_header.setProperty("class", "accent-title")
        self.lbl_header.setStyleSheet("font-size: 15px; font-weight: bold;")
        header_layout.addWidget(self.lbl_header, 1)
        layout.addLayout(header_layout)

        # Hedef URL Alanı
        lbl_url = QLabel(LanguageManager.tr("ui_yonlendirilecek_web_adresi_url"), self)
        lbl_url.setStyleSheet("font-weight: 600; font-size: 12px;")
        layout.addWidget(lbl_url)

        self.txt_url = QLineEdit(self)
        self.txt_url.setPlaceholderText("https://www.google.com")
        self.txt_url.setText(initial_url or "https://")
        self.txt_url.returnPressed.connect(self.accept)
        layout.addWidget(self.txt_url)

        # Bilgilendirme / İpucu Kartı (Tema uyumlu AuraInfoCard)
        self.hint_card = AuraInfoCard(
            text=LanguageManager.tr("ui_baglanti_eklenen_metin_mavi_ve_alti"),
            parent=self
        )
        layout.addWidget(self.hint_card)

        # Butonlar
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.btn_remove = None
        if has_existing_link:
            self.btn_remove = QPushButton(LanguageManager.tr("ui_baglantiyi_kaldir"), self)
            self.btn_remove.setObjectName("DangerBtn")
            self.btn_remove.setIcon(AuraIconFactory.icon_trash("#ffffff"))
            self.btn_remove.clicked.connect(self._on_remove)
            btn_layout.addWidget(self.btn_remove)

        btn_layout.addStretch()

        self.btn_cancel = QPushButton(LanguageManager.tr("cancel"), self)
        self.btn_cancel.setObjectName("CancelBtn")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_apply = QPushButton(LanguageManager.tr("save"), self)
        self.btn_apply.setObjectName("PrimaryBtn")
        self.btn_apply.setDefault(True)
        self.btn_apply.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_apply)

        layout.addLayout(btn_layout)

        # Temayı ve aktif font boyutunu pencereye uygula
        apply_dialog_theme(self, parent)

        # Otomatik odaklanma
        QTimer.singleShot(50, self._focus_url)

    def apply_theme(self, theme_name: str = "gray"):
        pal = get_theme_palette(theme_name)
        accent = pal.get("accent", "#38bdf8")
        if hasattr(self, "lbl_icon"):
            self.lbl_icon.setPixmap(AuraIconFactory.icon_link(accent).pixmap(22, 22))
        if hasattr(self, "hint_card") and hasattr(self.hint_card, "apply_theme"):
            self.hint_card.apply_theme(theme_name)

    def _focus_url(self):
        self.txt_url.setFocus()
        if self.txt_url.text() == "https://":
            self.txt_url.setCursorPosition(len("https://"))
        else:
            self.txt_url.selectAll()

    def _on_remove(self):
        self.remove_link = True
        self.accept()

    def get_data(self):
        return {
            "word": getattr(self, "initial_text", "").strip(),
            "url": self.txt_url.text().strip(),
            "remove": self.remove_link
        }


# --- 1.5. AKILLI HİZALAMA KILAVUZ ÇİZGİLERİ (SMART ALIGNMENT GUIDES) ---
class AlignmentGuideItem(QGraphicsItem):
    """
    Kullanıcı bir metin kutusunu sürüklerken diğer metin kutuları veya sayfa eksenleri
    ile hizalandığında beliren profesyonel, modern ve zarif hizalama kılavuz çizgileri
    (Smart Alignment Guides).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setZValue(9999)  # Daima tüm nesnelerin en üstünde gösterilir
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, False)
        self._guides = []  # List of dicts: {"orientation", "coord", "start", "end", "points"}
        self._bounding_rect = QRectF()
        self.hide()

    def set_guides(self, guides):
        self.prepareGeometryChange()
        self._guides = guides or []
        if not self._guides:
            self._bounding_rect = QRectF()
            self.hide()
            self.update()
            return

        min_x = float('inf')
        min_y = float('inf')
        max_x = float('-inf')
        max_y = float('-inf')

        for g in self._guides:
            if g.get("orientation") == "vertical":
                x = float(g["coord"])
                y1 = float(min(g["start"], g["end"]))
                y2 = float(max(g["start"], g["end"]))
                min_x = min(min_x, x - 15.0)
                max_x = max(max_x, x + 15.0)
                min_y = min(min_y, y1 - 15.0)
                max_y = max(max_y, y2 + 15.0)
            else:
                y = float(g["coord"])
                x1 = float(min(g["start"], g["end"]))
                x2 = float(max(g["start"], g["end"]))
                min_x = min(min_x, x1 - 15.0)
                max_x = max(max_x, x2 + 15.0)
                min_y = min(min_y, y - 15.0)
                max_y = max(max_y, y + 15.0)

        if min_x != float('inf'):
            self._bounding_rect = QRectF(min_x, min_y, max(1.0, max_x - min_x), max(1.0, max_y - min_y))
            self.show()
        else:
            self._bounding_rect = QRectF()
            self.hide()
        self.update()

    def clear(self):
        if self._guides:
            self.prepareGeometryChange()
            self._guides = []
            self._bounding_rect = QRectF()
            self.hide()
            self.update()

    def boundingRect(self) -> QRectF:
        return self._bounding_rect

    def paint(self, painter: QPainter, option, widget=None):
        if not self._guides:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Temalarla uyumlu, hem açık hem koyu sayfalarda net seçilen neon turkuaz kılavuz rengi
        halo_color = QColor(6, 182, 212, 70)       # Dış parlama (halo)
        line_color = QColor(6, 182, 212, 240)      # Keskin ana kılavuz çizgisi
        point_fill = QColor(255, 255, 255, 255)    # Kesişim noktası beyaz dolgu
        point_border = QColor(6, 182, 212, 255)    # Kesişim noktası turkuaz kenarlık

        halo_pen = QPen(halo_color, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        line_pen = QPen(line_color, 1.5, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap)
        line_pen.setDashPattern([5, 3])

        for g in self._guides:
            ori = g.get("orientation")
            coord = float(g.get("coord", 0.0))
            start = float(g.get("start", 0.0))
            end = float(g.get("end", 0.0))
            pts = g.get("points", [])

            if ori == "vertical":
                p1 = QPointF(coord, start)
                p2 = QPointF(coord, end)
            else:
                p1 = QPointF(start, coord)
                p2 = QPointF(end, coord)

            # 1. Dış parlama / halo efekti (kontrast sağlar)
            painter.setPen(halo_pen)
            painter.drawLine(p1, p2)

            # 2. Keskin kesikli kılavuz çizgisi
            painter.setPen(line_pen)
            painter.drawLine(p1, p2)

            # 3. Kesişim / hizalama noktaları
            painter.setPen(QPen(point_border, 1.5))
            painter.setBrush(QBrush(point_fill))
            for pt in pts:
                painter.drawEllipse(pt, 3.2, 3.2)

        painter.restore()


# --- 2. METİN KUTUSU TAŞIMA TUTAMACI (MOVE HANDLE - LEGACY DUMMY) ---
class TextMoveHandleItem(QGraphicsItem):
    """
    Eski harici tutamaç sınıfı. Adobe Acrobat standardı gereği metin kutuları
    artık doğrudan kutu kenarlığı üzerinden (SizeAllCursor) taşınmakta ve 8 adet entegre
    köşe/kenar tutamacı ile boyutlandırılmaktadır. Geriye dönük uyumluluk için korunmuştur.
    """
    def __init__(self, parent_text_item=None):
        super().__init__(parent_text_item)
        self.parent_text_item = parent_text_item
        self.hide()

    def boundingRect(self) -> QRectF:
        return QRectF()

    def paint(self, painter, option, widget=None):
        pass


# --- 3. DÜZENLENEBİLİR METİN KUTUSU ---
class EditableInlineTextItem(QGraphicsTextItem):
    def __init__(self, tab_doc, page_idx, pos, font_family="Arial", font_size=14, color=QColor(230, 230, 230), text="",
                 bold=False, italic=False, underline=False, alignment="left"):
        super().__init__(text)
        self.tab_doc = tab_doc
        self.page_idx = page_idx
        self.font_family = font_family
        self.font_size = font_size if (isinstance(font_size, (int, float)) and font_size > 0) else 14
        self.text_color = color if isinstance(color, QColor) else QColor(color)
        self.bold = bold
        self.italic = italic
        self.underline = underline
        self.alignment = Qt.AlignmentFlag.AlignLeft
        self.box_bg_color = None
        self.link_url = ""
        self.link_type = None
        self.link_raw = ""
        self.link_text = ""
        self.link_range = None
        self.manual_link = False
        self._last_selection_range = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, True)
        self.setPos(pos)
        self.setDefaultTextColor(self.text_color)
        opt = self.document().defaultTextOption()
        opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.document().setDefaultTextOption(opt)
        self._is_initializing = True
        try:
            self._apply_font()
            self.set_alignment(alignment, commit=False)
            self.document().contentsChanged.connect(self._update_text_width_constraint)
            self._update_text_width_constraint()
            self.setZValue(12)
            self.setAcceptHoverEvents(True)
            self.move_handle = None
            self._is_resizing = False
            self._active_handle = None
            self._is_box_dragging = False
            self._drag_start_scene = None
            self._item_start_pos = None
            self._orig_box_w = -1.0
            self._orig_box_pos = None
            self._user_set_width = False
            if not text:
                self.enable_editing()
            else:
                self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
                self._detect_and_apply_link(text)
        finally:
            self._is_initializing = False

    @property
    def alignment_str(self) -> str:
        if self.alignment in (Qt.AlignmentFlag.AlignHCenter, Qt.AlignmentFlag.AlignCenter):
            return "center"
        elif self.alignment == Qt.AlignmentFlag.AlignRight:
            return "right"
        elif self.alignment == Qt.AlignmentFlag.AlignJustify:
            return "justify"
        return "left"

    def set_box_background(self, color, commit: bool = True):
        """Kutunun arka plan rengini ayarlar; None şeffaf kutu demektir."""
        if color == self.box_bg_color:
            return
        self.box_bg_color = color
        self.update()
        if commit and hasattr(self.tab_doc, 'commit_text_box_background'):
            self.tab_doc.commit_text_box_background(self, color)

    def set_alignment(self, align, commit: bool = True):
        """Metin kutusu içerisindeki tüm paragrafların ve varsayılan seçeneğin hizalamasını ayarlar."""
        if isinstance(align, str):
            align_map = {
                "left": Qt.AlignmentFlag.AlignLeft,
                "center": Qt.AlignmentFlag.AlignHCenter,
                "right": Qt.AlignmentFlag.AlignRight,
                "justify": Qt.AlignmentFlag.AlignJustify
            }
            align = align_map.get(str(align).lower(), Qt.AlignmentFlag.AlignLeft)
        self.alignment = align

        opt = self.document().defaultTextOption()
        opt.setAlignment(align)
        self.document().setDefaultTextOption(opt)

        had_sel = False
        st, en = 0, 0
        try:
            cur_user = self.textCursor()
            if cur_user.hasSelection():
                had_sel = True
                st = cur_user.selectionStart()
                en = cur_user.selectionEnd()
        except Exception:
            pass

        cur = QTextCursor(self.document())
        cur.select(QTextCursor.SelectionType.Document)
        bf = cur.blockFormat()
        bf.setAlignment(align)
        cur.setBlockFormat(bf)

        if had_sel:
            try:
                restored_cur = QTextCursor(self.document())
                restored_cur.setPosition(st)
                restored_cur.setPosition(en, QTextCursor.MoveMode.KeepAnchor)
                self.setTextCursor(restored_cur)
                self._last_selection_range = (st, en)
            except Exception:
                pass

        self.prepareGeometryChange()
        self._update_text_width_constraint()
        self.update()
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()
        if commit and not getattr(self, '_is_initializing', False) and not getattr(self.tab_doc, '_is_restoring_drawings', False):
            if hasattr(self.tab_doc, 'commit_inline_text'):
                self.tab_doc.commit_inline_text(self)

    def delete_self(self):
        """Metin kutusunu belgeden, sahneden ve çizim kayıtlarından güvenle kaldırır."""
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud and hud.isVisible():
            hud.hide()
        if hasattr(self.tab_doc, 'clear_alignment_guides'):
            self.tab_doc.clear_alignment_guides()
        if hasattr(self, 'move_handle') and self.move_handle:
            if self.move_handle.scene():
                try:
                    self.scene().removeItem(self.move_handle)
                except Exception:
                    pass
        deleted_records = [d for d in getattr(self.tab_doc, 'drawings', []) if d.get("item_ref") is self]
        for d in deleted_records:
            if d in self.tab_doc.drawings:
                self.tab_doc.drawings.remove(d)
        if self.scene():
            try:
                self.scene().removeItem(self)
            except Exception:
                pass
        if getattr(self.tab_doc, 'active_text_item', None) is self:
            self.tab_doc.active_text_item = None
        if getattr(self.tab_doc, 'last_text_item', None) is self:
            self.tab_doc.last_text_item = None
        if deleted_records and hasattr(self.tab_doc, 'push_undo_action'):
            self.tab_doc.push_undo_action({"type": "erase", "deleted_items": deleted_records})
            self.tab_doc.notify_drawings_changed(self.page_idx)
        elif hasattr(self.tab_doc, 'notify_drawings_changed'):
            self.tab_doc.notify_drawings_changed(self.page_idx)
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

    def _zoom_factor(self) -> float:
        """Tutamaç ve kenarlık payının ekranda sabit boyutta kalması için görünüm ölçeğini dengeler."""
        view = getattr(self.tab_doc, 'view', None)
        try:
            scale = abs(view.transform().m11()) if view else 1.0
        except (AttributeError, RuntimeError):
            scale = 1.0
        return max(0.5, min(1.25, 1.0 / scale)) if scale > 0 else 1.0

    def _handle_rects(self) -> dict:
        # Yükseklik içeriğe göre oluştuğundan üst ve alt kenar tutamacı bulunmaz
        r = self.text_rect()
        s = 8.0 * self._zoom_factor()
        hs = s / 2.0
        cy = r.center().y()
        return {
            "tl": QRectF(r.left() - hs, r.top() - hs, s, s),
            "tr": QRectF(r.right() - hs, r.top() - hs, s, s),
            "r":  QRectF(r.right() - hs, cy - hs, s, s),
            "br": QRectF(r.right() - hs, r.bottom() - hs, s, s),
            "bl": QRectF(r.left() - hs, r.bottom() - hs, s, s),
            "l":  QRectF(r.left() - hs, cy - hs, s, s),
        }

    def _get_handle_at(self, pos: QPointF):
        if not (self.isSelected() or bool(self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditorInteraction)):
            return None
        rects = self._handle_rects()
        grab = 3.0 * self._zoom_factor()
        for name, rect in rects.items():
            if rect.adjusted(-grab, -grab, grab, grab).contains(pos):
                return name
        return None

    def _is_on_border(self, pos: QPointF) -> bool:
        r = self.text_rect()
        margin = 5.0 * self._zoom_factor()
        # Düzenlemede bant kutunun dışına kayar; ilk ve son harfler rahatça seçilebilsin
        is_editing = bool(self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditorInteraction)
        inset = 1.0 if is_editing else margin
        outer = r.adjusted(-margin, -margin, margin, margin)
        inner = r.adjusted(inset, inset, -inset, -inset)
        return outer.contains(pos) and not inner.contains(pos)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedChange:
            if not value and getattr(self.tab_doc, 'active_text_item', None) is self:
                self.tab_doc.active_text_item = None
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scene():
            page_idx = getattr(self, 'page_idx', 0)
            if hasattr(self.tab_doc, 'page_positions') and page_idx in self.tab_doc.page_positions:
                p = self.tab_doc.page_positions[page_idx]
                r = self.boundingRect()
                margin = 8.0
                min_x = p.get('left', 0.0) + margin
                max_x = max(min_x, p.get('right', min_x) - r.width() - margin)
                min_y = p.get('top', 0.0) + margin
                max_y = max(min_y, p.get('bottom', min_y) - r.height() - margin)
                clamped_x = max(min_x, min(value.x(), max_x))
                clamped_y = max(min_y, min(value.y(), max_y))
                return QPointF(clamped_x, clamped_y)
        elif change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged and self.scene():
            self._update_text_width_constraint()
        return super().itemChange(change, value)

    def text_rect(self) -> QRectF:
        doc = self.document()
        if not doc:
            r = super().boundingRect()
            if r.width() < 32.0:
                r.setWidth(32.0)
            return r
        h = max(24.0, doc.size().height())
        if getattr(self, '_user_set_width', False) and self.textWidth() > 0:
            w = max(32.0, self.textWidth())
        else:
            cur_align = getattr(self, 'alignment_str', 'left')
            max_w = self.textWidth() if self.textWidth() > 0 else 600.0
            # Harflerin kenar çizgisine veya sınıra yapışmasını önlemek için cömert sağ pay (28px)
            w = max(32.0, min(max_w, doc.idealWidth() + 28.0))
        return QRectF(0.0, 0.0, w, h)

    def background_rect(self) -> QRectF:
        """Arka plan rengi yazının çevresine oturur; elle boyutlandırılan kutu tümüyle boyanır."""
        box = self.text_rect()
        doc = self.document()
        if not doc or getattr(self, '_user_set_width', False) or self.alignment_str == "justify":
            return box
        width = min(box.width(), max(32.0, doc.idealWidth()))
        shift = {"center": (box.width() - width) / 2.0, "right": box.width() - width}.get(self.alignment_str, 0.0)
        return QRectF(shift, 0.0, width, box.height())

    def boundingRect(self) -> QRectF:
        # Ekstra sağ pay (+12px) ile en sondaki harfin veya eğimli karakterlerin (k, f, y vb.)
        # hiçbir şekilde kenardan kesilmemesini garanti altına alıyoruz
        return self.text_rect().adjusted(-9.0, -9.0, 12.0, 9.0)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        if self.isSelected():
            path.addRect(self.boundingRect())
        else:
            path.addRect(self.text_rect().adjusted(-6.0, -6.0, 6.0, 6.0))
        return path

    def update_move_handle_position(self):
        pass

    def _update_text_width_constraint(self):
        """Metin kutusunun boyutunu içeriğe göre dinamik ayarla; sayfa sınırlarında (sağda) otomatik sarma uygula."""
        try:
            doc = self.document()
            if not doc:
                return

            # Her metin veya karakter değişiminde QGraphicsScene'e geometrinin güncellendiğini bildir
            # Böylece sahnenin mekansal indeksleme ağacı güncel kalarak son harfin kırpılmasını önler
            self.prepareGeometryChange()

            margin = 12.0
            max_avail_w = 600.0
            if hasattr(self.tab_doc, 'page_positions') and self.tab_doc.page_positions:
                p_info = self.tab_doc.page_positions.get(self.page_idx)
                if p_info:
                    page_right = p_info.get('right', p_info.get('left', 0.0) + p_info.get('width', 600.0))
                    cur_x = self.pos().x()
                    min_box_w = 40.0
                    # Metin kutusu sayfanın sağ kenarından taşmayacak şekilde izin verilen maksimum genişlik
                    max_avail_w = max(min_box_w, (page_right - margin) - cur_x)

            if getattr(self, '_user_set_width', False) and self.textWidth() > 0:
                if self.textWidth() > max_avail_w:
                    self.setTextWidth(max_avail_w)
                self.update()
                return

            # Metin sarma modunun daima açık olduğundan emin ol
            opt = doc.defaultTextOption()
            if opt.wrapMode() != QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere:
                opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
                doc.setDefaultTextOption(opt)

            cur_align = getattr(self, 'alignment_str', 'left')
            if cur_align != 'left':
                target_box_w = min(max_avail_w, max(40.0, doc.idealWidth() + 20.0))
                if abs(self.textWidth() - target_box_w) > 0.5:
                    self.setTextWidth(target_box_w)
            else:
                # Left align: daima max_avail_w genişlik sınırı ile sabit tut,
                # böylece metin yazılırken veya satır atlanırken harfler/kelimeler aniden aşağı zıplamaz
                if abs(self.textWidth() - max_avail_w) > 0.5:
                    self.setTextWidth(max_avail_w)

            self.update()
        except Exception:
            pass

    def paint(self, painter, option, widget=None):
        if self.box_bg_color:
            painter.fillRect(self.background_rect(), QColor(self.box_bg_color))
        if option is not None:
            opt = QStyleOptionGraphicsItem(option)
            opt.exposedRect = self.boundingRect()
            # Qt'nin seçili metin öğesine çizdiği kesikli çerçeve devre dışı bırakılır.
            opt.state &= ~(QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_HasFocus)
            super().paint(painter, opt, widget)
        else:
            super().paint(painter, option, widget)
        is_editing =bool(self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditorInteraction)
        is_sel = self.isSelected()

        # 1. Çerçeve ve Boyutlandırma Tutamaçları
        # Yazarken belge üzerinde yalnızca metin ve imleç görünür; çerçeve seçim modunda çizilir.
        if is_sel and not is_editing:
            # Kutu seçildiğinde (taşıma/boyutlandırma modu) düz çerçeve ve 8 tutamaç çizilir
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            border_col = QColor(56, 189, 248, 220)
            painter.setPen(QPen(border_col, 1.2, Qt.PenStyle.SolidLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            r = self.text_rect().adjusted(0.5, 0.5, -0.5, -0.5)
            painter.drawRect(r)

            # Adobe Acrobat stili 8 seçim ve boyutlandırma tutamacı (yalnızca seçim modundayken)
            rects = self._handle_rects()
            handle_pen = QPen(border_col, 1.2)
            handle_brush = QBrush(QColor("#ffffff"))
            painter.setPen(handle_pen)
            painter.setBrush(handle_brush)
            for h_rect in rects.values():
                painter.drawRect(h_rect)
            painter.restore()


    def _apply_font(self):
        fs = self.font_size if (isinstance(self.font_size, (int, float)) and self.font_size > 0) else 14
        dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
        pixel_size = max(8, int(round(fs * dpi)))
        font = QFont(self.font_family or "Arial")
        font.setPixelSize(pixel_size)
        font.setBold(self.bold)
        font.setItalic(self.italic)
        font.setUnderline(self.underline)
        self.setFont(font)

    def apply_format_to_selection(self, *, bold=None, italic=None, underline=None, strikeout=None, font_size=None, color=None, font_family=None):
        """
        Metin kutusu içinde seçilen harflerin veya aralığın kalınlığını, boyutunu,
        rengini veya yazı tipini SADECE seçili karakterler için uygular.
        """
        cur = self.textCursor()
        # Eğer buton tıklaması sırasında seçim odağı kaybolmuşsa son seçilen aralığı geri yükle
        if not cur.hasSelection() and getattr(self, '_last_selection_range', None):
            st, en = self._last_selection_range
            doc_len = len(self.toPlainText())
            if 0 <= st < en <= doc_len:
                cur.setPosition(st)
                cur.setPosition(en, QTextCursor.MoveMode.KeepAnchor)

        fmt = QTextCharFormat()
        if bold is not None:
            fmt.setFontWeight(QFont.Weight.Bold.value if bold else QFont.Weight.Normal.value)
        if italic is not None:
            fmt.setFontItalic(bool(italic))
        if underline is not None:
            fmt.setFontUnderline(bool(underline))
        if strikeout is not None:
            fmt.setFontStrikeOut(bool(strikeout))
        if font_size is not None and font_size > 0:
            dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
            pixel_size = max(8, int(round(float(font_size) * dpi)))
            target_fam = str(font_family) if font_family else self.font_family
            font_obj = QFont(target_fam or "Arial")
            font_obj.setPixelSize(pixel_size)
            if bold is not None:
                font_obj.setBold(bool(bold))
            elif getattr(self, 'bold', False):
                font_obj.setBold(True)
            if italic is not None:
                font_obj.setItalic(bool(italic))
            elif getattr(self, 'italic', False):
                font_obj.setItalic(True)
            if underline is not None:
                font_obj.setUnderline(bool(underline))
            elif getattr(self, 'underline', False):
                font_obj.setUnderline(True)
            fmt.setFont(font_obj)
        c_obj = None
        if color is not None:
            c = QColor(color) if isinstance(color, str) else color
            if isinstance(c, QColor) and c.isValid():
                c_obj = c
                fmt.setForeground(QBrush(c))
        if font_family is not None and font_family:
            fmt.setFontFamily(str(font_family))

        all_selected = (cur.hasSelection() and cur.selectionStart() == 0 and cur.selectionEnd() == len(self.toPlainText()))

        if cur.hasSelection():
            cur.mergeCharFormat(fmt)
            self.setTextCursor(cur)
            self._last_selection_range = (cur.selectionStart(), cur.selectionEnd())
        else:
            cur_all = QTextCursor(self.document())
            cur_all.select(QTextCursor.SelectionType.Document)
            cur_all.mergeCharFormat(fmt)
            cur = self.textCursor()
            cur.mergeCharFormat(fmt)
            self.setTextCursor(cur)

        if not cur.hasSelection() or all_selected:
            if font_size is not None and font_size > 0:
                self.font_size = float(font_size)
            if c_obj is not None and c_obj.isValid():
                self.text_color = c_obj
            if bold is not None:
                self.bold = bool(bold)
            if italic is not None:
                self.italic = bool(italic)
            if underline is not None:
                self.underline = bool(underline)
            if font_family is not None and font_family:
                self.font_family = str(font_family)
            self._apply_font()

        self.prepareGeometryChange()
        self._update_text_width_constraint()
        self.setFocus()
        self.update()
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

        self.tab_doc.commit_inline_text(self)
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud and hud.isVisible():
            hud.update_ui_from_selection()
            hud.reposition_above_selection()
        if hasattr(self.tab_doc, 'main_window') and hasattr(self.tab_doc.main_window, 'text_popup'):
            popup = self.tab_doc.main_window.text_popup
            if popup and popup.isVisible():
                popup.sync_with_item_selection(self)
        self.update_move_handle_position()

    def get_selection_format(self) -> dict:
        cur = self.textCursor()
        if not cur.hasSelection() and getattr(self, '_last_selection_range', None):
            st, en = self._last_selection_range
            if 0 <= st < en <= len(self.toPlainText()):
                cur.setPosition(st)
                cur.setPosition(en, QTextCursor.MoveMode.KeepAnchor)

        full_text = self.toPlainText()
        doc_len = len(full_text)

        if cur.hasSelection():
            st = cur.selectionStart()
            en = cur.selectionEnd()
            sel_text = full_text[st:en]
            non_space_indices = [st + i for i, ch in enumerate(sel_text) if not ch.isspace()]
            if not non_space_indices:
                non_space_indices = list(range(st, en))
        else:
            pos = cur.position()
            non_space_indices = [max(0, pos - 1)] if pos > 0 else ([0] if doc_len > 0 else [])

        if not non_space_indices:
            return {
                "bold": bool(self.bold),
                "italic": bool(self.italic),
                "underline": bool(self.underline),
                "strikeout": bool(self.textCursor().charFormat().fontStrikeOut()),
                "font_size": float(self.font_size),
                "color": self.text_color,
                "font_family": self.font_family,
                "href": getattr(self, "link_url", ""),
                "is_link": bool(getattr(self, "link_url", "")),
                "alignment": getattr(self, "alignment_str", "left")
            }

        bolds = []
        italics = []
        underlines = []
        strikeouts = []
        font_sizes = []
        colors = []
        families = []
        hrefs = []

        doc = self.document()
        for p in non_space_indices:
            chk = QTextCursor(doc)
            chk.setPosition(p)
            chk.setPosition(min(p + 1, doc_len), QTextCursor.MoveMode.KeepAnchor)
            fmt = chk.charFormat()
            w = fmt.fontWeight()
            if w <= 0:
                is_b = self.bold
            else:
                is_b = (w >= QFont.Weight.Bold.value) if isinstance(w, int) else (w >= QFont.Weight.Bold)
            bolds.append(bool(is_b))
            italics.append(bool(fmt.fontItalic()))
            underlines.append(bool(fmt.fontUnderline()))
            strikeouts.append(bool(fmt.fontStrikeOut()))
            px_size = fmt.font().pixelSize() if hasattr(fmt, 'font') else 0
            pt_size = fmt.fontPointSize()
            dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
            if px_size > 0:
                fs = px_size / dpi
            elif pt_size > 0:
                fs = pt_size
            else:
                fs = self.font_size
            font_sizes.append(float(fs))
            c = fmt.foreground().color()
            if not c.isValid() or c.alpha() == 0:
                c = self.text_color
            colors.append(c)
            fam = fmt.font().family() if hasattr(fmt, 'font') else ""
            families.append(fam or self.font_family)
            if fmt.isAnchor() and fmt.anchorHref():
                hrefs.append(fmt.anchorHref())

        sel_bold = all(bolds) if bolds else bool(self.bold)
        sel_italic = all(italics) if italics else bool(self.italic)
        sel_underline = all(underlines) if underlines else bool(self.underline)
        sel_size = font_sizes[0] if font_sizes else float(self.font_size)
        sel_color = colors[0] if colors else self.text_color
        sel_family = families[0] if families else self.font_family
        sel_href = hrefs[0] if hrefs else ""
        sel_is_link = bool(hrefs) or (not cur.hasSelection() and bool(getattr(self, "link_url", "")))

        return {
            "bold": sel_bold,
            "italic": sel_italic,
            "underline": sel_underline,
            "strikeout": all(strikeouts) if strikeouts else False,
            "font_size": sel_size,
            "color": sel_color,
            "font_family": sel_family,
            "href": sel_href,
            "is_link": sel_is_link,
            "alignment": getattr(self, "alignment_str", "left")
        }

    def get_fragments(self) -> list:
        """
        Metin belgesindeki tüm görsel satırları (hem Enter ile ayrılan paragrafları
        hem de otomatik sarılan satırları) ve her bir satır içindeki farklı
        biçimlendirilmiş harf parçalarını (fragments) döndürür.
        Böylece PDF çıktısı ile ekrandaki görsel satırlar birebir eşleşir.
        """
        frags = []
        doc = self.document()
        dpi = getattr(self.tab_doc, 'base_render_dpi', 1.5)
        block = doc.begin()
        while block.isValid():
            layout = block.layout()
            blk_pos = block.position()
            line_count = layout.lineCount() if layout else 0

            raw_frags = []
            it = block.begin()
            while not it.atEnd():
                f = it.fragment()
                if f.isValid():
                    txt = f.text().replace("\xa0", " ")
                    if txt:
                        fmt = f.charFormat()
                        px_size = fmt.font().pixelSize() if hasattr(fmt, 'font') else 0
                        pt_size = fmt.fontPointSize()
                        if px_size > 0:
                            fs = px_size / dpi
                        elif pt_size > 0:
                            fs = pt_size
                        else:
                            fs = self.font_size
                        col = fmt.foreground().color()
                        if not col.isValid():
                            col = self.text_color
                        w_val = fmt.fontWeight()
                        f_bold = (w_val >= QFont.Weight.Bold.value) if isinstance(w_val, int) else (w_val >= QFont.Weight.Bold)
                        f_fam = fmt.font().family() if hasattr(fmt, 'font') else ""
                        f_pos = f.position() - blk_pos
                        f_len = f.length()
                        raw_frags.append({
                            "start": f_pos,
                            "end": f_pos + f_len,
                            "text": txt,
                            "font_size": float(fs),
                            "font_family": f_fam or self.font_family,
                            "bold": bool(f_bold),
                            "italic": fmt.fontItalic(),
                            "underline": fmt.fontUnderline(),
                            "strikeout": fmt.fontStrikeOut(),
                            "color": col,
                            "href": fmt.anchorHref() if fmt.isAnchor() else ""
                        })
                it += 1

            if line_count <= 1 or not raw_frags:
                clean_frags = [{k: v for k, v in rf.items() if k not in ("start", "end")} for rf in raw_frags]
                frags.append(clean_frags)
            else:
                for i in range(line_count):
                    line = layout.lineAt(i)
                    l_st = line.textStart()
                    l_en = l_st + line.textLength()
                    line_frags = []
                    for rf in raw_frags:
                        o_st = max(rf["start"], l_st)
                        o_en = min(rf["end"], l_en)
                        if o_st < o_en:
                            sub_txt = rf["text"][o_st - rf["start"] : o_en - rf["start"]]
                            if sub_txt:
                                frag_copy = {k: v for k, v in rf.items() if k not in ("start", "end")}
                                frag_copy["text"] = sub_txt
                                line_frags.append(frag_copy)
                    if line_frags:
                        frags.append(line_frags)

            block = block.next()
        return frags

    def show_floating_hud(self):
        if not hasattr(self.tab_doc, 'view') or not self.tab_doc.view:
            return
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud is None:
            from src.ui.popups import TextFloatingFormatHUD
            hud = TextFloatingFormatHUD(self.tab_doc.view.viewport(), self.tab_doc)
            self.tab_doc.text_floating_hud = hud

        cur = self.textCursor()
        if not cur.hasSelection():
            hud.hide()
            return

        hud.attach_to_text_item(self)
        hud.update_ui_from_selection()
        hud.reposition_above_selection()
        hud.show()
        hud.raise_()

    def hide_floating_hud(self):
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud and hud.isVisible():
            hud.hide()

    def _check_selection_and_update_hud(self):
        cur = self.textCursor()
        if cur.hasSelection():
            st = cur.selectionStart()
            en = cur.selectionEnd()
            if st < en:
                self._last_selection_range = (st, en)
                self.show_floating_hud()
                if hasattr(self.tab_doc, 'main_window') and hasattr(self.tab_doc.main_window, 'text_popup'):
                    popup = self.tab_doc.main_window.text_popup
                    if popup and popup.isVisible():
                        popup.sync_with_item_selection(self)
                return
        self.hide_floating_hud()

    def _detect_and_apply_link(self, text):
        if getattr(self, 'manual_link', False):
            if getattr(self, 'link_text', ''):
                self.format_link_substring(self.link_text, self.link_url, char_range=getattr(self, 'link_range', None))
            elif getattr(self, 'link_url', ''):
                self.format_entire_text_as_link(self.link_url)
            return

        detected = detect_hyperlink(text)
        if detected:
            self.link_url = detected["url"]
            self.link_type = detected["type"]
            self.link_raw = detected["raw"]
            self.setToolTip(detected["tooltip"])
            if self.link_url:
                self.format_entire_text_as_link(self.link_url)
            elif not self.underline:
                self.underline = True
                self._apply_font()
        else:
            self.link_url = ""
            self.link_type = None
            self.link_raw = ""
            self.link_text = ""
            self.setToolTip("")

    def format_link_substring(self, substring: str, url: str, char_range: tuple = None):
        """
        Metin içindeki belirli bir kelimeyi veya seçilen aralığı hyperlink şeklinde
        mavi renkte (#1a73e8) ve altı çizili olarak biçimlendirir.
        Aynı kelimeden birden fazla olsa dahi SADECE seçilen aralıktaki kelime bağlantı yapılır.
        Diğer kelimeler orijinal renginde ve biçiminde kalır.
        """
        if not url:
            self.clear_link_formatting(char_range=char_range)
            return

        if not url.startswith(('http://', 'https://', 'mailto:', 'tel:')):
            url = 'https://' + url

        self._suppress_auto_link = False
        self.link_url = url
        self.link_type = "url"
        self.manual_link = True

        doc = self.document()
        full_text = doc.toPlainText()

        fs = self.font_size if (isinstance(self.font_size, (int, float)) and self.font_size > 0) else 14
        base_font = QFont(self.font_family, int(fs))
        base_font.setBold(self.bold)
        base_font.setItalic(self.italic)
        base_font.setUnderline(self.underline)

        link_fmt = QTextCharFormat()
        link_fmt.setAnchor(True)
        link_fmt.setAnchorHref(url)
        # Standart web hyperlink mavisi: #1a73e8
        link_fmt.setForeground(QBrush(QColor("#1a73e8")))
        link_fmt.setFontUnderline(True)

        target_span = None
        sub = substring.strip() if substring else ""

        # 1. Açıkça belirtilmiş char_range varsa ve metinle uyumluysa
        if char_range and isinstance(char_range, (list, tuple)) and len(char_range) == 2:
            st, en = int(char_range[0]), int(char_range[1])
            if 0 <= st < en <= len(full_text):
                span_text = full_text[st:en]
                if not sub or span_text.strip() == sub or span_text == sub:
                    target_span = (st, en)
                    sub = span_text.strip()

        # 2. Kaydedilmiş self.link_range varsa
        if not target_span and getattr(self, "link_range", None):
            lr = self.link_range
            if isinstance(lr, (list, tuple)) and len(lr) == 2:
                st, en = int(lr[0]), int(lr[1])
                if 0 <= st < en <= len(full_text):
                    span_text = full_text[st:en]
                    if not sub or span_text.strip() == sub or span_text == sub:
                        target_span = (st, en)
                        sub = span_text.strip()

        # 3. Eğer aralık kaymışsa veya sadece sub verilmişse: En yakın tek eşleşmeyi bul
        if not target_span and sub and sub in full_text:
            all_indices = []
            idx = 0
            while True:
                idx = full_text.find(sub, idx)
                if idx == -1:
                    break
                all_indices.append(idx)
                idx += len(sub)
            if all_indices:
                old_start = 0
                if char_range and isinstance(char_range, (list, tuple)):
                    old_start = int(char_range[0])
                elif getattr(self, "link_range", None):
                    old_start = int(self.link_range[0])
                best_idx = min(all_indices, key=lambda i: abs(i - old_start))
                target_span = (best_idx, best_idx + len(sub))

        cursor = QTextCursor(doc)
        if target_span:
            st, en = target_span
            cursor.setPosition(st)
            cursor.setPosition(en, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(link_fmt)
            self.link_range = (st, en)
            self.link_text = full_text[st:en]
            self.link_raw = self.link_text
            self.setToolTip(LanguageManager.tr("ui_baglanti_uzerine_tiklayarak_siteye_gidin", url=url, link_text=self.link_text))
        else:
            # Tüm metin bağlantı
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.mergeCharFormat(link_fmt)
            self.link_range = (0, len(full_text))
            self.link_text = ""
            self.link_raw = url
            self.setToolTip(LanguageManager.tr("ui_baglanti_tiklayarak_siteye_gidin", url=url))

        self.prepareGeometryChange()
        self.update()
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

        self.tab_doc.commit_inline_text(self)
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud and hud.isVisible():
            hud.update_ui_from_selection()
            hud.reposition_above_selection()
        if hasattr(self.tab_doc, 'main_window') and hasattr(self.tab_doc.main_window, 'text_popup'):
            popup = self.tab_doc.main_window.text_popup
            if popup and popup.isVisible():
                popup.sync_with_item_selection(self)

    def format_entire_text_as_link(self, url: str):
        self.format_link_substring("", url, char_range=None)

    def clear_link_formatting(self, char_range: tuple = None):
        doc = self.document()
        full_text = doc.toPlainText()
        doc_len = len(full_text)

        target_range = char_range
        cur = self.textCursor()
        if target_range is None and cur.hasSelection():
            target_range = (cur.selectionStart(), cur.selectionEnd())
        elif target_range is None and getattr(self, "link_range", None):
            target_range = self.link_range

        # Eğer imleç veya seçim bir bağlantının içindeyse bağlantının tamamına genişlet
        if target_range and 0 <= target_range[0] <= target_range[1] <= doc_len:
            st, en = target_range
            if st < doc_len:
                c_test = QTextCursor(doc)
                c_test.setPosition(st)
                c_test.setPosition(min(st + 1, doc_len), QTextCursor.MoveMode.KeepAnchor)
                if c_test.charFormat().isAnchor():
                    target_href = c_test.charFormat().anchorHref()
                    while st > 0:
                        c_prev = QTextCursor(doc)
                        c_prev.setPosition(st - 1)
                        c_prev.setPosition(st, QTextCursor.MoveMode.KeepAnchor)
                        if c_prev.charFormat().isAnchor() and (not target_href or c_prev.charFormat().anchorHref() == target_href):
                            st -= 1
                        else:
                            break
                    while en < doc_len:
                        c_next = QTextCursor(doc)
                        c_next.setPosition(en)
                        c_next.setPosition(en + 1, QTextCursor.MoveMode.KeepAnchor)
                        if c_next.charFormat().isAnchor() and (not target_href or c_next.charFormat().anchorHref() == target_href):
                            en += 1
                        else:
                            break
                    target_range = (st, en)

        fmt_clear = QTextCharFormat()
        fmt_clear.setAnchor(False)
        fmt_clear.setAnchorHref("")
        fmt_clear.setFontUnderline(bool(self.underline))
        fmt_clear.setForeground(QBrush(self.text_color))

        if target_range and 0 <= target_range[0] < target_range[1] <= doc_len:
            st, en = target_range
            c_clear = QTextCursor(doc)
            c_clear.setPosition(st)
            c_clear.setPosition(en, QTextCursor.MoveMode.KeepAnchor)
            c_clear.mergeCharFormat(fmt_clear)
        else:
            c_clear = QTextCursor(doc)
            c_clear.select(QTextCursor.SelectionType.Document)
            c_clear.mergeCharFormat(fmt_clear)

        # Belgede başka bağlantı kalıp kalmadığını denetle
        remaining_links = False
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                f = it.fragment()
                if f.isValid() and f.charFormat().isAnchor():
                    remaining_links = True
                    break
                it += 1
            if remaining_links:
                break
            block = block.next()

        if not remaining_links:
            self.link_url = ""
            self.link_type = None
            self.link_raw = ""
            self.link_text = ""
            self.link_range = None
            self.manual_link = False
            self.setToolTip("")

        self._suppress_auto_link = True
        self.prepareGeometryChange()
        self.update()
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

        self.tab_doc.commit_inline_text(self)
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud and hud.isVisible():
            hud.update_ui_from_selection()
            hud.reposition_above_selection()
        if hasattr(self.tab_doc, 'main_window') and hasattr(self.tab_doc.main_window, 'text_popup'):
            popup = self.tab_doc.main_window.text_popup
            if popup and popup.isVisible():
                popup.sync_with_item_selection(self)

    def open_link_dialog(self, prefill_word="", char_range=None):
        cur = self.textCursor()
        target_range = char_range
        selected_text = prefill_word

        # Eğer bir seçim aralığı verilmemişse ve imleç üzerinde bir seçim varsa aralığı yakala
        if target_range is None and cur.hasSelection():
            raw_sel = cur.selectedText()
            lead_spaces = len(raw_sel) - len(raw_sel.lstrip())
            trail_spaces = len(raw_sel) - len(raw_sel.rstrip())
            s_start = cur.selectionStart() + lead_spaces
            s_end = cur.selectionEnd() - trail_spaces
            if s_start < s_end:
                target_range = (s_start, s_end)
                if not selected_text:
                    selected_text = raw_sel.strip()

        # Eğer hala hedef aralık yoksa ama bu öğede kayıtlı bir aralık varsa
        if target_range is None and getattr(self, "link_range", None):
            target_range = self.link_range
            if not selected_text:
                selected_text = getattr(self, "link_text", "")

        fmt_sel = self.get_selection_format()
        initial_word = selected_text or getattr(self, "link_text", "")
        initial_url = fmt_sel.get("href", "") or getattr(self, "link_url", "") or "https://"
        has_existing = bool(fmt_sel.get("is_link", False)) or bool(getattr(self, "link_url", "")) or getattr(self, "manual_link", False)

        parent_widget = (self.tab_doc.main_window if getattr(self, "tab_doc", None) and getattr(self.tab_doc, "main_window", None) else (self.scene().views()[0] if self.scene() and self.scene().views() else None))
        dlg = AuraLinkInputDialog(
            parent_widget,
            initial_text=initial_word,
            initial_url=initial_url,
            has_existing_link=has_existing
        )
        if dlg.exec():
            data = dlg.get_data()
            if data['remove']:
                self.clear_link_formatting(char_range=target_range)
                self.tab_doc.commit_inline_text(self)
            else:
                target_url = data['url']
                target_word = data['word'] or selected_text
                if target_url:
                    if not target_url.startswith(('http://', 'https://', 'mailto:', 'tel:')):
                        target_url = 'https://' + target_url
                    self.format_link_substring(target_word, target_url, char_range=target_range)
                    self.tab_doc.commit_inline_text(self)

    def enable_editing(self):
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
        self.setFocus()
        self.setSelected(True)
        if self.tab_doc:
            self.tab_doc.active_text_item = self
            self.tab_doc.last_text_item = self
        self.setCursor(Qt.CursorShape.IBeamCursor)
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

    def hoverEnterEvent(self, event):
        self.hoverMoveEvent(event)
        super().hoverEnterEvent(event)

    def hoverMoveEvent(self, event):
        h_name = self._get_handle_at(event.pos())
        if h_name:
            cursor_map = {
                "tl": Qt.CursorShape.SizeFDiagCursor,
                "br": Qt.CursorShape.SizeFDiagCursor,
                "tr": Qt.CursorShape.SizeBDiagCursor,
                "bl": Qt.CursorShape.SizeBDiagCursor,
                "l":  Qt.CursorShape.SizeHorCursor,
                "r":  Qt.CursorShape.SizeHorCursor,
            }
            self.setCursor(cursor_map.get(h_name, Qt.CursorShape.ArrowCursor))
            self.setToolTip("")
            super().hoverMoveEvent(event)
            return

        if self._is_on_border(event.pos()):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            self.setToolTip(LanguageManager.tr("direct_edit_move_hint", default=LanguageManager.tr("ui_metin_kutusunu_tasimak_icin_surukleyin")))
            super().hoverMoveEvent(event)
            return

        if self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditorInteraction:
            self.setCursor(Qt.CursorShape.IBeamCursor)
            self.setToolTip("")
            super().hoverMoveEvent(event)
            return

        anc = self.document().documentLayout().anchorAt(event.pos())
        if anc:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(LanguageManager.tr("ui_baglanti_tiklayarak_siteye_gidin_2", anc=anc))
        elif getattr(self, "link_url", "") and not getattr(self, "link_text", ""):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(LanguageManager.tr("ui_baglanti_tiklayarak_siteye_gidin_3", link_url=self.link_url))
        elif getattr(self, "link_type", None) == "tc":
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            val = getattr(self, "link_raw", "") or self.toPlainText().strip()
            self.setToolTip(LanguageManager.tr("ui_t_c_kimlik_no_tiklayarak_panoya", val=val))
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            self.setToolTip("")
        super().hoverMoveEvent(event)

    def hoverLeaveEvent(self, event):
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverLeaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.enable_editing()
        cur = self.textCursor()
        layout = self.document().documentLayout()
        char_idx = layout.hitTest(event.pos(), Qt.HitTestAccuracy.ExactHit)
        if char_idx < 0:
            char_idx = layout.hitTest(event.pos(), Qt.HitTestAccuracy.FuzzyHit)

        if cur.hasSelection():
            cur.clearSelection()
            if char_idx >= 0:
                cur.setPosition(char_idx)
            self.setTextCursor(cur)
            self._check_selection_and_update_hud()
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            event.accept()
            return

        if char_idx >= 0:
            cur.setPosition(char_idx)
            cur.select(QTextCursor.SelectionType.WordUnderCursor)
            self.setTextCursor(cur)
        self._check_selection_and_update_hud()
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()
        event.accept()

    def mousePressEvent(self, event):
        is_editing = bool(self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditorInteraction)

        if event.button() == Qt.MouseButton.LeftButton:
            # 1. 8 Adet boyutlandırma tutamacı kontrolü
            h_name = self._get_handle_at(event.pos())
            if h_name:
                self._is_resizing = True
                self._active_handle = h_name
                self._drag_start_scene = event.scenePos()
                self._orig_box_w = self.textWidth() if self.textWidth() > 0 else max(40.0, self.text_rect().width())
                self._orig_box_pos = self.pos()
                event.accept()
                return

            # 2. Kenarlık veya düzenlenmeyen kutunun gövdesi: Seç ve sürüklenebilir yap
            on_border = self._is_on_border(event.pos())
            if on_border or not is_editing:
                self._was_selected_on_press = self.isSelected()
                self._press_on_border = on_border
                if not self.isSelected() and self.scene():
                    self.scene().clearSelection()
                self._is_box_dragging = True
                self._box_moved = False
                self.setSelected(True)
                self.setFocus()
                self.tab_doc.active_text_item = self
                self.tab_doc.last_text_item = self
                self._drag_start_scene = event.scenePos()
                self._item_start_pos = self.pos()
                if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                    self.tab_doc.view.viewport().update()
                event.accept()
                return

            # 3. Düzenleme sırasında metin içi tıklama: İmleç konumlandır veya harf seç
            self._press_pos = event.pos()
            self._had_selection_on_press = self.textCursor().hasSelection()
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                anc = self.document().documentLayout().anchorAt(event.pos())
                if anc:
                    QDesktopServices.openUrl(QUrl(anc))
                    event.accept()
                    return
            super().mousePressEvent(event)
            return

        super().mousePressEvent(event)

    def _on_box_clicked(self, pos: QPointF, modifiers):
        """Sürüklenmeden biten tıklama: İlk tıklama seçer ve bağlantıyı açar, ikincisi düzenler."""
        if not getattr(self, '_was_selected_on_press', False):
            if modifiers & Qt.KeyboardModifier.ControlModifier:
                return
            anc = self.document().documentLayout().anchorAt(pos)
            if anc:
                QDesktopServices.openUrl(QUrl(anc))
                return
            link_type = getattr(self, "link_type", "url")
            if link_type == "tc":
                val = getattr(self, "link_raw", "") or self.toPlainText().strip()
                QApplication.clipboard().setText(val)
                main_win = getattr(self.tab_doc, 'main_window', None)
                status_bar = getattr(main_win, "statusBar", lambda: None)()
                if status_bar:
                    status_bar.showMessage(LanguageManager.tr("ui_t_c_kimlik_no_panoya_kopyalandi", val=val), 4000)
                return
            if getattr(self, "link_url", "") and not getattr(self, "link_text", ""):
                QDesktopServices.openUrl(QUrl(self.link_url))
            return

        self.enable_editing()
        layout = self.document().documentLayout()
        char_idx = layout.hitTest(pos, Qt.HitTestAccuracy.ExactHit)
        if char_idx < 0:
            char_idx = layout.hitTest(pos, Qt.HitTestAccuracy.FuzzyHit)
        if char_idx >= 0:
            cur = self.textCursor()
            cur.setPosition(char_idx)
            self.setTextCursor(cur)
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

    def leave_editing(self):
        """Düzenlemeden çıkar, kutuyu seçili bırakır; boş kutu temizlenir."""
        if not self.toPlainText().strip():
            self.finish_editing()
            return
        cur = self.textCursor()
        cur.clearSelection()
        self.setTextCursor(cur)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.hide_floating_hud()
        self.setSelected(True)
        self.setFocus()
        self.tab_doc.commit_inline_text(self)
        self.update()

    def mouseMoveEvent(self, event):
        if getattr(self, '_is_resizing', False) and self._active_handle:
            if hasattr(self.tab_doc, 'auto_scroll_during_drag'):
                self.tab_doc.auto_scroll_during_drag(event.scenePos())
            delta = event.scenePos() - self._drag_start_scene
            h = self._active_handle
            min_w = 40.0

            self._user_set_width = True
            if "r" in h:
                new_w = max(min_w, self._orig_box_w + delta.x())
                self.prepareGeometryChange()
                self.setTextWidth(new_w)
            elif "l" in h:
                new_w = max(min_w, self._orig_box_w - delta.x())
                diff = self._orig_box_w - new_w
                self.prepareGeometryChange()
                self.setPos(self._orig_box_pos.x() + diff, self.pos().y())
                self.setTextWidth(new_w)

            self.update()
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            event.accept()
            return

        if getattr(self, '_is_box_dragging', False) and (event.buttons() & Qt.MouseButton.LeftButton):
            page_idx = getattr(self, 'page_idx', 0)
            if hasattr(self.tab_doc, 'auto_scroll_during_drag'):
                self.tab_doc.auto_scroll_during_drag(event.scenePos(), page_idx=page_idx)
            delta = event.scenePos() - self._drag_start_scene
            if getattr(self, '_box_moved', False) or delta.manhattanLength() > 3:
                self._box_moved = True
                raw_pos = self._item_start_pos + delta
                tab_doc = self.tab_doc
                br = self.boundingRect()

                # Yalnızca eklenen sayfa sınırlarında kal
                if hasattr(tab_doc, 'page_positions') and page_idx in tab_doc.page_positions:
                    p = tab_doc.page_positions[page_idx]
                    min_x = p.get('left', 0.0)
                    max_x = min_x + max(0.0, p.get('width', 0.0) - br.width())
                    min_y = p.get('top', 0.0)
                    max_y = min_y + max(0.0, p.get('height', 0.0) - br.height())
                    raw_pos = QPointF(max(min_x, min(raw_pos.x(), max_x)), max(min_y, min(raw_pos.y(), max_y)))

                if tab_doc and hasattr(tab_doc, 'compute_smart_snap'):
                    new_pos, guides = tab_doc.compute_smart_snap(
                        ignore_item=self,
                        raw_pos=raw_pos,
                        w=br.width(),
                        h=br.height(),
                        page_idx=page_idx,
                        snap_to_grid=True
                    )
                    if hasattr(tab_doc, 'page_positions') and page_idx in tab_doc.page_positions:
                        p = tab_doc.page_positions[page_idx]
                        min_x = p.get('left', 0.0)
                        max_x = min_x + max(0.0, p.get('width', 0.0) - br.width())
                        min_y = p.get('top', 0.0)
                        max_y = min_y + max(0.0, p.get('height', 0.0) - br.height())
                        new_pos = QPointF(max(min_x, min(new_pos.x(), max_x)), max(min_y, min(new_pos.y(), max_y)))
                    self.setPos(new_pos)
                    if hasattr(tab_doc, 'show_alignment_guides'):
                        tab_doc.show_alignment_guides(guides)
                else:
                    self.setPos(raw_pos)

                hud = getattr(tab_doc, 'text_floating_hud', None)
                if hud and hud.isVisible():
                    hud.reposition_above_selection()

                if tab_doc and hasattr(tab_doc, 'view') and tab_doc.view:
                    tab_doc.view.viewport().update()
                event.accept()
                return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if getattr(self, '_is_resizing', False):
            self._is_resizing = False
            self._active_handle = None
            self.tab_doc.commit_inline_text(self)
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                self.tab_doc.view.viewport().update()
            event.accept()
            return

        if getattr(self, '_is_box_dragging', False):
            self._is_box_dragging = False
            if not getattr(self, '_box_moved', False):
                if not getattr(self, '_press_on_border', False):
                    self._on_box_clicked(event.pos(), event.modifiers())
                event.accept()
                return
            tab_doc = self.tab_doc
            if tab_doc:
                if hasattr(tab_doc, 'clear_alignment_guides'):
                    tab_doc.clear_alignment_guides()

                tab_doc.commit_inline_text(self)
                if hasattr(tab_doc, 'view') and tab_doc.view:
                    tab_doc.view.viewport().update()
            event.accept()
            return

        super().mouseReleaseEvent(event)
        if getattr(self, '_had_selection_on_press', False):
            press_pos = getattr(self, '_press_pos', None)
            if press_pos is not None and (event.pos() - press_pos).manhattanLength() < 4:
                cur = self.textCursor()
                if cur.hasSelection():
                    layout = self.document().documentLayout()
                    char_idx = layout.hitTest(event.pos(), Qt.HitTestAccuracy.ExactHit)
                    if char_idx < 0:
                        char_idx = layout.hitTest(event.pos(), Qt.HitTestAccuracy.FuzzyHit)
                    if char_idx >= 0:
                        cur.clearSelection()
                        cur.setPosition(char_idx)
                        self.setTextCursor(cur)
            self._had_selection_on_press = False
        self._check_selection_and_update_hud()

    def finish_editing(self):
        """
        Adobe Acrobat standardı: Metin kutusu düzenleme modunu temizce sonlandırır.
        Eğer metin kutusu boş bırakılmışsa otomatik olarak temizlenir.
        Doluysa düzenleme modu kapatılır, seçim temizlenir ve değişiklikler kaydedilir.
        """
        content = self.toPlainText().strip()
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        if hud and hud.isVisible():
            hud.hide()

        if not content:
            self.delete_self()
            return

        cur = self.textCursor()
        if cur.hasSelection():
            self._last_selection_range = (cur.selectionStart(), cur.selectionEnd())
            cur.clearSelection()
            self.setTextCursor(cur)

        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.setSelected(False)
        self.clearFocus()
        if getattr(self.tab_doc, 'active_text_item', None) is self:
            self.tab_doc.active_text_item = None

        self.tab_doc.commit_inline_text(self)
        if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
            self.tab_doc.view.viewport().update()

    def keyPressEvent(self, event):
        mods = event.modifiers()
        key = event.key()

        # Metin kutusu düzenleme modunda değilken (NoTextInteraction) ve kutu seçiliyken Delete/Backspace ile silme veya Kopyalama
        if self.textInteractionFlags() == Qt.TextInteractionFlag.NoTextInteraction and self.isSelected():
            if mods & Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_C:
                if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                    self.tab_doc.copy_selected_item(self)
                    event.accept()
                    return
            if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                self.delete_self()
                event.accept()
                return
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_F2):
                self.enable_editing()
                cur = self.textCursor()
                cur.movePosition(QTextCursor.MoveOperation.End)
                self.setTextCursor(cur)
                event.accept()
                return
            step = 10.0 if mods & Qt.KeyboardModifier.ShiftModifier else 1.0
            nudges = {Qt.Key.Key_Left: (-step, 0.0), Qt.Key.Key_Right: (step, 0.0),
                      Qt.Key.Key_Up: (0.0, -step), Qt.Key.Key_Down: (0.0, step)}
            if key in nudges:
                dx, dy = nudges[key]
                self.setPos(self.pos() + QPointF(dx, dy))
                self.tab_doc.commit_inline_text(self)
                event.accept()
                return

        # Klavye kısayolları ile zengin metin biçimlendirme veya Kutu Kopyalama
        if mods & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_C:
                cur = self.textCursor()
                if not cur.hasSelection():
                    if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                        self.tab_doc.copy_selected_item(self)
                        event.accept()
                        return
            if key == Qt.Key.Key_B:
                fmt = self.get_selection_format()
                self.apply_format_to_selection(bold=not fmt["bold"])
                event.accept()
                return
            elif key == Qt.Key.Key_I:
                fmt = self.get_selection_format()
                self.apply_format_to_selection(italic=not fmt["italic"])
                event.accept()
                return
            elif key == Qt.Key.Key_U:
                fmt = self.get_selection_format()
                self.apply_format_to_selection(underline=not fmt["underline"])
                event.accept()
                return
            elif key == Qt.Key.Key_X and mods & Qt.KeyboardModifier.ShiftModifier:
                fmt = self.get_selection_format()
                self.apply_format_to_selection(strikeout=not fmt["strikeout"])
                event.accept()
                return
            elif key == Qt.Key.Key_L:
                self.set_alignment("left")
                event.accept()
                return
            elif key == Qt.Key.Key_E:
                self.set_alignment("center")
                event.accept()
                return
            elif key == Qt.Key.Key_R:
                self.set_alignment("right")
                event.accept()
                return
            elif key == Qt.Key.Key_J:
                self.set_alignment("justify")
                event.accept()
                return
            elif key in (Qt.Key.Key_BracketRight, Qt.Key.Key_Greater):  # Ctrl+] veya Ctrl+>
                fmt = self.get_selection_format()
                new_size = min(120, int(round(fmt["font_size"])) + 2)
                self.apply_format_to_selection(font_size=new_size)
                event.accept()
                return
            elif key in (Qt.Key.Key_BracketLeft, Qt.Key.Key_Less):  # Ctrl+[ veya Ctrl+<
                fmt = self.get_selection_format()
                new_size = max(8, int(round(fmt["font_size"])) - 2)
                self.apply_format_to_selection(font_size=new_size)
                event.accept()
                return

        if key == Qt.Key.Key_Escape:
            if self.textInteractionFlags() & Qt.TextInteractionFlag.TextEditorInteraction:
                self.leave_editing()
            else:
                self.setSelected(False)
                self.clearFocus()
            event.accept()
            return

        super().keyPressEvent(event)
        self._update_text_width_constraint()
        if hasattr(self.tab_doc, 'commit_inline_text'):
            self.tab_doc.commit_inline_text(self)

    def keyReleaseEvent(self, event):
        super().keyReleaseEvent(event)
        self._check_selection_and_update_hud()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.tab_doc:
            self.tab_doc.active_text_item = self
            self.tab_doc.last_text_item = self

    def focusOutEvent(self, event):
        super().focusOutEvent(event)

        # Kayan hızlı biçimlendirme çubuğuna veya ayar popup'larına tıklanmışsa düzenleme modundan çıkma
        hud = getattr(self.tab_doc, 'text_floating_hud', None)
        focus_w = QApplication.focusWidget()
        mouse_pos = QCursor.pos()

        # 1. Fare kayan hızlı biçimlendirme çubuğunun üzerindeyse çıkma
        if hud and hud.isVisible():
            if hasattr(self.tab_doc, 'view') and self.tab_doc.view:
                vp = self.tab_doc.view.viewport()
                if hud.geometry().contains(vp.mapFromGlobal(mouse_pos)):
                    return

        # 2. Fare araç çubuğu metin ayar penceresi veya araç butonu üzerindeyse çıkma
        text_popup = getattr(getattr(self.tab_doc, 'main_window', None), 'text_popup', None)
        if text_popup and text_popup.isVisible():
            if text_popup.rect().contains(text_popup.mapFromGlobal(mouse_pos)):
                return
        main_win = getattr(self.tab_doc, 'main_window', None)
        btn_text = getattr(main_win, 'btn_text', None)
        if btn_text and btn_text.isVisible() and btn_text.rect().contains(btn_text.mapFromGlobal(mouse_pos)):
            return

        # 3. Aktif bir popup (ör. renk seçici QMenu) veya modal pencere (QColorDialog) açıksa çıkma
        active_popup = QApplication.activePopupWidget()
        if active_popup:
            return
        active_modal = QApplication.activeModalWidget()
        if isinstance(active_modal, (QColorDialog, QDialog)):
            return

        # 4. Odaklanan widget HUD, text_popup, QMenu veya QColorDialog hiyerarşisi içindeyse çıkma
        curr = focus_w
        while curr:
            if hud and (curr == hud or hud.isAncestorOf(curr)):
                return
            if text_popup and (curr == text_popup or text_popup.isAncestorOf(curr)):
                return
            if btn_text and (curr == btn_text or btn_text.isAncestorOf(curr)):
                return
            if isinstance(curr, (QColorDialog, QMenu)):
                return
            curr = curr.parent()

        self.finish_editing()

    def contextMenuEvent(self, event):
        cur = self.textCursor()
        anc = self.document().documentLayout().anchorAt(event.pos())

        # Eğer halihazırda bir seçim yoksa ve tıklandığı yer bir kelime üzerindeyse o kelimeyi seç
        if not cur.hasSelection():
            layout = self.document().documentLayout()
            char_pos = layout.hitTest(event.pos(), Qt.HitTestAccuracy.ExactHit)
            if char_pos >= 0:
                cur.setPosition(char_pos)
                cur.select(QTextCursor.SelectionType.WordUnderCursor)
                if cur.selectedText().strip():
                    self.setTextCursor(cur)

        selected_text = cur.selectedText().strip()
        raw_sel = cur.selectedText()
        target_range = None
        if cur.hasSelection() and selected_text:
            lead_spaces = len(raw_sel) - len(raw_sel.lstrip())
            trail_spaces = len(raw_sel) - len(raw_sel.rstrip())
            s_start = cur.selectionStart() + lead_spaces
            s_end = cur.selectionEnd() - trail_spaces
            if s_start < s_end:
                target_range = (s_start, s_end)

        menu = QMenu()
        menu.setStyleSheet("""
            QMenu { background-color: #242426; color: #f1f5f9; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 6px 18px; border-radius: 4px; font-size: 12px; }
            QMenu::item:selected { background-color: #0284c7; color: #ffffff; }
        """)

        # Yalnızca belirli bir kelime bağlantı ise, sadece o kelimeye tıklandığında link menüsü aktif olur
        if getattr(self, "link_text", ""):
            active_url = anc
            has_link = bool(anc)
        else:
            active_url = anc or getattr(self, "link_url", "")
            has_link = bool(active_url or getattr(self, "manual_link", False))

        link_type = getattr(self, "link_type", "url")
        link_raw = getattr(self, "link_raw", "") or self.toPlainText().strip()

        act_action = None
        act_copy = None

        if active_url and link_type != "tc":
            if link_type == "phone":
                act_action = menu.addAction(LanguageManager.tr("ui_numarayi_ara", link_raw=link_raw))
                act_copy = menu.addAction(LanguageManager.tr("ui_telefon_numarasini_kopyala"))
            elif link_type == "email":
                act_action = menu.addAction(LanguageManager.tr("ui_e_posta_gonder", link_raw=link_raw))
                act_copy = menu.addAction("E-Posta Adresini Kopyala")
            else:
                act_action = menu.addAction(f"Siteye Git ({active_url})")
                act_copy = menu.addAction(LanguageManager.tr("ui_baglanti_adresini_kopyala"))
            menu.addSeparator()
        elif link_type == "tc":
            act_copy = menu.addAction(f"T.C. Kimlik No Kopyala ({link_raw})")
            menu.addSeparator()

        # Harf / Kelime Düzeyinde Hızlı Biçimlendirme Seçenekleri
        act_bold = None
        act_italic = None
        act_underline = None
        if cur.hasSelection() and selected_text:
            fmt = self.get_selection_format()
            is_bold = fmt.get("bold", False)
            is_italic = fmt.get("italic", False)
            is_underline = fmt.get("underline", False)

            act_bold = menu.addAction(LanguageManager.tr("ui_kalin_bold", value='  ✓' if is_bold else ''))
            act_italic = menu.addAction(LanguageManager.tr("ui_italik_italic", value='  ✓' if is_italic else ''))
            act_underline = menu.addAction(LanguageManager.tr("ui_alti_cizili_underline", value='  ✓' if is_underline else ''))

            size_menu = menu.addMenu(LanguageManager.tr("ui_yazi_tipi_boyutu"))
            curr_sz = int(round(fmt.get("font_size", 14)))
            for sz in [9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 72]:
                act_sz = size_menu.addAction(f"{sz} pt{'  ✓' if sz == curr_sz else ''}")
                act_sz.triggered.connect(lambda _, s=sz: self.apply_format_to_selection(font_size=s))

            color_menu = menu.addMenu(LanguageManager.tr("direct_edit_font_color"))
            colors = [
                (LanguageManager.tr("clr_black"), "#000000"),
                (LanguageManager.tr("clr_white"), "#ffffff"),
                (LanguageManager.tr("clr_red"), "#e53935"),
                (LanguageManager.tr("clr_blue"), "#1e88e5"),
                (LanguageManager.tr("clr_green"), "#43a047"),
                (LanguageManager.tr("clr_yellow"), "#fdd835"),
                (LanguageManager.tr("clr_orange"), "#fb8c00"),
                (LanguageManager.tr("clr_purple"), "#8e24aa"),
            ]
            for col_name, col_hex in colors:
                act_c = color_menu.addAction(col_name)
                pix = QPixmap(12, 12)
                pix.fill(QColor(col_hex))
                act_c.setIcon(QIcon(pix))
                act_c.triggered.connect(lambda _, c=col_hex: self.apply_format_to_selection(color=QColor(c)))

            act_custom_c = color_menu.addAction(LanguageManager.tr("background_color_custom"))
            def _choose_custom_color():
                c = QColorDialog.getColor(fmt.get("color", QColor("#000000")), None, LanguageManager.tr("ui_choose_text_color"))
                if c.isValid():
                    self.apply_format_to_selection(color=c)
            act_custom_c.triggered.connect(_choose_custom_color)
            menu.addSeparator()

        if selected_text:
            act_link = menu.addAction(LanguageManager.tr("ui_ifadesine_baglanti_ekle_duzenle", selected_text=selected_text))
            target_word_hint = selected_text
        else:
            act_link = menu.addAction(LanguageManager.tr("ui_baglanti_hyperlink_ekle_duzenle_2"))
            target_word_hint = ""

        act_edit_txt = menu.addAction(LanguageManager.tr("ui_metni_duzenle"))
        act_rm_link = menu.addAction(LanguageManager.tr("ui_baglantiyi_kaldir"))
        if not has_link:
            act_rm_link.setEnabled(False)

        menu.addSeparator()

        from src.core.i18n import LanguageManager
        from src.ui.icons import AuraIconFactory
        from src.ui.popups import POPUP_THEME_SPECS

        main_win = getattr(self.tab_doc, 'main_window', None)
        th_name = getattr(main_win, 'current_theme', 'gray') if main_win else 'gray'
        spec = POPUP_THEME_SPECS.get(th_name, POPUP_THEME_SPECS.get("dark", {}))
        icon_col = spec.get("tab_text", spec.get("main_text", "#cbd5e1"))

        # Metin Hizalama Alt Menüsü
        align_menu = menu.addMenu(LanguageManager.tr("text_sec_align"))
        cur_align = getattr(self, "alignment_str", "left")

        act_al_left = align_menu.addAction(f"{LanguageManager.tr('align_left')}{'  ✓' if cur_align == 'left' else ''}")
        act_al_left.setIcon(AuraIconFactory.icon_align_left(16, "#ffffff" if cur_align == "left" else icon_col))
        act_al_left.triggered.connect(lambda: self.set_alignment("left"))

        act_al_center = align_menu.addAction(f"{LanguageManager.tr('align_center')}{'  ✓' if cur_align == 'center' else ''}")
        act_al_center.setIcon(AuraIconFactory.icon_align_center(16, "#ffffff" if cur_align == "center" else icon_col))
        act_al_center.triggered.connect(lambda: self.set_alignment("center"))

        act_al_right = align_menu.addAction(f"{LanguageManager.tr('align_right')}{'  ✓' if cur_align == 'right' else ''}")
        act_al_right.setIcon(AuraIconFactory.icon_align_right(16, "#ffffff" if cur_align == "right" else icon_col))
        act_al_right.triggered.connect(lambda: self.set_alignment("right"))

        act_al_justify = align_menu.addAction(f"{LanguageManager.tr('align_justify')}{'  ✓' if cur_align == 'justify' else ''}")
        act_al_justify.setIcon(AuraIconFactory.icon_align_justify(16, "#ffffff" if cur_align == "justify" else icon_col))
        act_al_justify.triggered.connect(lambda: self.set_alignment("justify"))

        menu.addSeparator()
        act_grid = menu.addAction(AuraIconFactory.icon_all_grid(icon_col), LanguageManager.tr("align_to_grid", default="Grid'e Hizala"))
        menu.addSeparator()
        act_copy_box = menu.addAction(AuraIconFactory.icon_copy(icon_col), LanguageManager.tr("ui_copy_text_box") + shortcut_label(" (Ctrl+C)"))
        menu.addSeparator()
        act_delete_box = menu.addAction(LanguageManager.tr("delete_text_box"))
        act_delete_box.setIcon(AuraIconFactory.icon_trash("#ef4444"))

        chosen = menu.exec(event.screenPos())
        if act_action and chosen == act_action:
            QDesktopServices.openUrl(QUrl(active_url))
        elif act_copy and chosen == act_copy:
            val_to_copy = link_raw if link_type in ("tc", "phone", "email") else (active_url or self.toPlainText().strip())
            QApplication.clipboard().setText(val_to_copy)
            status_bar = getattr(self.tab_doc.main_window, "statusBar", lambda: None)()
            if status_bar:
                status_bar.showMessage(LanguageManager.tr("ui_panoya_kopyalandi", val_to_copy=val_to_copy), 3000)
        elif act_bold and chosen == act_bold:
            self.apply_format_to_selection(bold=not is_bold)
        elif act_italic and chosen == act_italic:
            self.apply_format_to_selection(italic=not is_italic)
        elif act_underline and chosen == act_underline:
            self.apply_format_to_selection(underline=not is_underline)
        elif chosen == act_edit_txt:
            self.enable_editing()
        elif chosen == act_link:
            self.open_link_dialog(prefill_word=target_word_hint, char_range=target_range)
        elif chosen == act_rm_link:
            self.clear_link_formatting()
            self.tab_doc.commit_inline_text(self)
        elif chosen == act_grid:
            if hasattr(self.tab_doc, 'snap_item_to_grid'):
                self.tab_doc.snap_item_to_grid(self, self.page_idx)
        elif chosen == act_copy_box:
            if self.tab_doc and hasattr(self.tab_doc, 'copy_selected_item'):
                self.tab_doc.copy_selected_item(self)
        elif chosen == act_delete_box:
            self.delete_self()
        event.accept()


# --- 2.4. TAM EKRAN ARAÇ ÇUBUĞU TUTAMACI (FULLSCREEN TOOLBAR GRIP) ---
class FullscreenToolbarGrip(QWidget):
    """
    Sürükle-bırak tutamacı.
    Minimalist antialiased grip deseni ile panelin kolayca sürüklenmesini sağlar.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip(LanguageManager.tr("ui_surukleyip_birak_ekranin_kenarlarina_tasi"))
        self.is_horizontal = False
        self.setFixedSize(36, 14)

    def set_orientation(self, is_horizontal):
        self.is_horizontal = is_horizontal
        if is_horizontal:
            self.setFixedSize(14, 36)
        else:
            self.setFixedSize(36, 14)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 110))

        if self.is_horizontal:
            xs = [4, 9]
            ys = [12, 18, 24]
        else:
            xs = [12, 18, 24]
            ys = [4, 9]

        for x in xs:
            for y in ys:
                p.drawEllipse(QPointF(float(x), float(y)), 1.5, 1.5)
        p.end()


# --- 2.5. TAM EKRAN 4 KENARLI SÜRÜKLENEBİLİR ARAÇ ÇUBUĞU (FULLSCREEN SLIDE TOOLBAR) ---
class FullscreenSlideToolbar(QFrame):
    """
    Tam ekran modunda ekranın 4 kenarında (sol, sağ, üst, alt) durabilen,
    fare kenara yaklaştığında kayarak açılan, fare uzaklaştığında kendiliğinden gizlenen
    modern ve minimalist araç çubuğu.
    Kullanıcı paneli tutamaçtan veya herhangi bir yerinden sürükleyip bırakarak (drag-and-drop)
    istediği kenara (sol, sağ, üst, alt) taşıyabilir.
    İçerik: Tutamaç (Grip), Seçim Aracı (Select), El Aracı (Pan), Kare Seçim Aracı (Selection Tool),
    Çizim (Pen), Vurgulayıcı (Highlighter), Silgi (Eraser), Metin Kutusu (Text), İşaretçi (Laser Pointer) ve Tam Ekrandan Çıkış.
    """
    STYLE_NORMAL = """
        QFrame#FullscreenToolbarFrame {
            background-color: rgba(26, 26, 28, 0.94);
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 14px;
        }
        QToolButton {
            background-color: transparent;
            border: none;
            border-radius: 8px;
            padding: 6px;
        }
        QToolButton:hover {
            background-color: rgba(255, 255, 255, 0.16);
        }
        QToolButton:checked {
            background-color: #0284c7;
        }
    """

    STYLE_DRAGGING = """
        QFrame#FullscreenToolbarFrame {
            background-color: rgba(26, 26, 28, 0.96);
            border: 1.5px solid #38bdf8;
            border-radius: 14px;
        }
        QToolButton {
            background-color: transparent;
            border: none;
            border-radius: 8px;
            padding: 6px;
        }
        QToolButton:hover {
            background-color: rgba(255, 255, 255, 0.16);
        }
        QToolButton:checked {
            background-color: #0284c7;
        }
    """

    def __init__(self, main_window):
        super().__init__(main_window)
        self.setObjectName("FullscreenToolbarFrame")
        self.main_window = main_window
        self._active_popup = None

        settings = QSettings("AuraPDF", "PDFViewer")
        edge = settings.value("fullscreen_toolbar_edge", None, type=str)
        if not edge:
            edge = settings.value("fullscreen_toolbar_side", "left", type=str)
        if edge not in ("left", "right", "top", "bottom"):
            edge = "left"
        self.edge = edge
        self.edge_offset_ratio = settings.value("fullscreen_toolbar_offset", 0.5, type=float)

        self.box_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        self.box_layout.setContentsMargins(6, 6, 6, 6)
        self.box_layout.setSpacing(6)

        # Sürükle-bırak tutamacı
        self.grip = FullscreenToolbarGrip(self)
        self.box_layout.addWidget(self.grip)

        self.buttons = {}
        tools = [
            ('select', AuraIconFactory.icon_cursor(), LanguageManager.tr("tool_tip_select")),
            ('pan', AuraIconFactory.icon_select_pan(), LanguageManager.tr("tool_tip_pan")),
            ('selection_tool', AuraIconFactory.icon_select_rect("#38bdf8"), LanguageManager.tr("tool_tip_selection")),
            ('pen', AuraIconFactory.icon_pen("#0284c7"), LanguageManager.tr("tool_tip_pen")),
            ('highlighter', AuraIconFactory.icon_highlighter("#eab308"), LanguageManager.tr("tool_tip_highlighter")),
            ('eraser', AuraIconFactory.icon_eraser("#ef4444"), LanguageManager.tr("tool_tip_eraser")),
            ('text', AuraIconFactory.icon_text_tool("#ec4899"), LanguageManager.tr("tool_tip_text")),
            ('insert', AuraIconFactory.icon_insert("#10b981"), LanguageManager.tr("insert_btn_tip")),
            ('pointer', AuraIconFactory.icon_pointer("#ef4444"), LanguageManager.tr("tool_tip_pointer"))
        ]

        for name, icon, tip in tools:
            btn = QToolButton(self)
            btn.setIcon(icon)
            btn.setIconSize(QSize(24, 24))
            btn.setToolTip(tip)
            if name != 'insert':
                btn.setCheckable(True)
            btn.setFixedSize(40, 40)
            btn.clicked.connect(lambda checked=False, n=name: self._on_tool_clicked(n))
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos, n=name: self._on_tool_context_menu(n))
            self.box_layout.addWidget(btn)
            self.buttons[name] = btn

        self.sep = QFrame(self)
        self.sep.setFrameShape(QFrame.Shape.NoFrame)
        self.sep.setStyleSheet('border: none; background-color: rgba(255, 255, 255, 0.15);')
        self.box_layout.addWidget(self.sep)

        self.btn_exit = QToolButton(self)
        self.btn_exit.setIcon(AuraIconFactory.icon_fullscreen())
        self.btn_exit.setToolTip(LanguageManager.tr("ui_tam_ekrandan_cik_f11_esc"))
        self.btn_exit.setFixedSize(40, 40)
        self.btn_exit.clicked.connect(self._on_exit_fullscreen)
        self.box_layout.addWidget(self.btn_exit)

        # Sürükleme durumu takibi
        self._is_dragging = False
        self._drag_start_pos = None
        self._drag_start_panel_pos = None
        self._drag_target_button = None

        # Olay filtresi: panel, tutamaç ve butonlardan sürüklemeyi yakalar
        self.installEventFilter(self)
        self.grip.installEventFilter(self)
        for btn in self.buttons.values():
            btn.installEventFilter(self)
        self.btn_exit.installEventFilter(self)

        self.anim = QPropertyAnimation(self, b"pos", self)
        enable_anim = settings.value("enable_animations", True, type=bool)
        self.anim.setDuration(220 if enable_anim else 0)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.setInterval(1600)
        self.hide_timer.timeout.connect(self.slide_out)

        self.is_slid_in = False
        self._apply_edge_layout(self.edge)

        current_th = settings.value("app_theme", "gray")
        if current_th == "navy":
            current_th = "gray"
        self.apply_theme(current_th)

        self.hide()

    def apply_theme(self, theme_name: str = "gray", spec: Optional[dict] = None):
        if theme_name == "navy":
            theme_name = "gray"
        if not spec:
            from src.ui.popups import POPUP_THEME_SPECS
            spec = POPUP_THEME_SPECS.get(theme_name, POPUP_THEME_SPECS.get("gray", {}))

        tb_bg = spec.get("tb_bg", "#1c1c1c")
        tb_border = spec.get("tb_border", "#404040")
        accent = spec.get("accent", "#388bfd")
        btn_hover = spec.get("btn_hover", "rgba(255, 255, 255, 0.16)")

        self.STYLE_NORMAL = f"""
            QFrame#FullscreenToolbarFrame {{
                background-color: {tb_bg};
                border: 1px solid {tb_border};
                border-radius: 14px;
            }}
            QToolButton {{
                background-color: transparent;
                border: none;
                border-radius: 8px;
                padding: 6px;
            }}
            QToolButton:hover {{
                background-color: {btn_hover};
            }}
            QToolButton:checked {{
                background-color: {accent};
            }}
        """
        self.STYLE_DRAGGING = f"""
            QFrame#FullscreenToolbarFrame {{
                background-color: {tb_bg};
                border: 1.5px solid {accent};
                border-radius: 14px;
            }}
            QToolButton {{
                background-color: transparent;
                border: none;
                border-radius: 8px;
                padding: 6px;
            }}
            QToolButton:hover {{
                background-color: {btn_hover};
            }}
            QToolButton:checked {{
                background-color: {accent};
            }}
        """
        checked_css = get_checked_tool_css(theme_name)
        self.STYLE_NORMAL += checked_css
        self.STYLE_DRAGGING += checked_css
        self.setStyleSheet(self.STYLE_DRAGGING if getattr(self, '_is_dragging', False) else self.STYLE_NORMAL)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(2, 4)
        self.setGraphicsEffect(shadow)

    @property
    def side(self):
        return self.edge

    @side.setter
    def side(self, val):
        self.edge = val

    def _apply_edge_layout(self, edge):
        self.edge = edge
        is_horiz = edge in ('top', 'bottom')
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        if is_horiz:
            self.box_layout.setDirection(QBoxLayout.Direction.LeftToRight)
            self.grip.set_orientation(is_horizontal=True)
            self.sep.setFixedSize(1, 36)
            self.setFixedHeight(54)
        else:
            self.box_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            self.grip.set_orientation(is_horizontal=False)
            self.sep.setFixedSize(36, 1)
            self.setFixedWidth(54)
        self.adjustSize()

    def set_edge(self, edge):
        if edge not in ("left", "right", "top", "bottom"):
            return
        if hasattr(self.main_window, 'ensure_distinct_fullscreen_edges'):
            self.main_window.ensure_distinct_fullscreen_edges(self, edge)
        self._apply_edge_layout(edge)
        settings = QSettings("AuraPDF", "PDFViewer")
        settings.setValue("fullscreen_toolbar_edge", self.edge)
        settings.setValue("fullscreen_toolbar_side", self.edge)
        settings.setValue("fullscreen_toolbar_offset", self.edge_offset_ratio)
        self.slide_in()
        self.hide_timer.start(3000)

    def eventFilter(self, watched, event):
        if watched is getattr(self, '_active_popup', None):
            if event.type() in (QEvent.Type.Hide, QEvent.Type.Close):
                self._active_popup = None
                self.hide_timer.start(2500)

        if event.type() == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, 'globalPosition') else event.globalPos()
                self._drag_start_panel_pos = self.pos()
                self._is_dragging = False
                self._drag_target_button = watched if isinstance(watched, QToolButton) else None
        elif event.type() == QEvent.Type.MouseMove:
            if self._drag_start_pos and (event.buttons() & Qt.MouseButton.LeftButton):
                cur_pos = event.globalPosition().toPoint() if hasattr(event, 'globalPosition') else event.globalPos()
                diff = cur_pos - self._drag_start_pos
                if not self._is_dragging and diff.manhattanLength() > 6:
                    self._is_dragging = True
                    self.hide_timer.stop()
                    self.anim.stop()
                    if getattr(self, '_active_popup', None) and self._active_popup.isVisible():
                        self._active_popup.close()
                    self.setStyleSheet(self.STYLE_DRAGGING)
                    if self._drag_target_button:
                        self._drag_target_button.setDown(False)
                if self._is_dragging:
                    new_x = self._drag_start_panel_pos.x() + diff.x()
                    new_y = self._drag_start_panel_pos.y() + diff.y()
                    new_x = max(0, min(self.main_window.width() - self.width(), new_x))
                    new_y = max(0, min(self.main_window.height() - self.height(), new_y))
                    self.move(new_x, new_y)
                    return True
        elif event.type() == QEvent.Type.MouseButtonRelease:
            if self._is_dragging:
                self._finish_drag()
                return True
            self._drag_start_pos = None
            self._drag_target_button = None
        elif event.type() == QEvent.Type.MouseButtonDblClick:
            if watched in (self, self.grip):
                self.reset_to_center()
                return True
        return super().eventFilter(watched, event)

    def reset_to_center(self):
        self.edge_offset_ratio = 0.5
        settings = QSettings("AuraPDF", "PDFViewer")
        settings.setValue("fullscreen_toolbar_offset", 0.5)
        self.slide_in()

    def reset_to_default(self):
        self.edge_offset_ratio = 0.5
        self.set_edge("left")

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e1e24;
                color: #f1f5f9;
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #388bfd;
            }
        """)
        menu_dock = menu.addMenu(LanguageManager.tr("fs_dock_position"))
        for edge_key, label_key in [('left', 'fs_dock_left'), ('right', 'fs_dock_right'), ('top', 'fs_dock_top'), ('bottom', 'fs_dock_bottom')]:
            act = menu_dock.addAction(LanguageManager.tr(label_key))
            act.setCheckable(True)
            act.setChecked(self.edge == edge_key)
            act.triggered.connect(lambda chk=False, ek=edge_key: self.set_edge(ek))
        menu.addSeparator()
        act_center = menu.addAction(AuraIconFactory.icon_refresh(), LanguageManager.tr("fs_center_position"))
        act_center.triggered.connect(self.reset_to_center)
        act_reset = menu.addAction(AuraIconFactory.icon_refresh(), LanguageManager.tr("fullscreen_tb_reset_pos"))
        act_reset.triggered.connect(self.reset_to_default)
        menu.exec(event.globalPos())

    def _finish_drag(self):
        self._is_dragging = False
        self._drag_start_pos = None
        self._drag_target_button = None
        self.setStyleSheet(self.STYLE_NORMAL)

        win_w = max(1, self.main_window.width())
        win_h = max(1, self.main_window.height())
        center_x = self.x() + self.width() / 2.0
        center_y = self.y() + self.height() / 2.0

        norm_left = center_x / win_w
        norm_right = 1.0 - norm_left
        norm_top = center_y / win_h
        norm_bottom = 1.0 - norm_top

        min_norm = min(norm_left, norm_right, norm_top, norm_bottom)
        if min_norm == norm_top:
            new_edge = 'top'
            self.edge_offset_ratio = max(0.08, min(0.92, center_x / float(win_w)))
        elif min_norm == norm_bottom:
            new_edge = 'bottom'
            self.edge_offset_ratio = max(0.08, min(0.92, center_x / float(win_w)))
        elif min_norm == norm_left:
            new_edge = 'left'
            self.edge_offset_ratio = max(0.08, min(0.92, center_y / float(win_h)))
        else:
            new_edge = 'right'
            self.edge_offset_ratio = max(0.08, min(0.92, center_y / float(win_h)))

        settings = QSettings("AuraPDF", "PDFViewer")
        settings.setValue("fullscreen_toolbar_offset", self.edge_offset_ratio)
        self.set_edge(new_edge)

    def update_active_tool(self, tool_name):
        for name, btn in self.buttons.items():
            if not btn.isCheckable():
                continue
            btn.blockSignals(True)
            if tool_name == 'ruler':
                btn.setChecked(name == 'selection_tool')
            else:
                btn.setChecked(name == tool_name)
            btn.blockSignals(False)

        if 'selection_tool' in self.buttons:
            btn_sel = self.buttons['selection_tool']
            if tool_name == 'ruler':
                btn_sel.setIcon(AuraIconFactory.icon_ruler("#38bdf8"))
            else:
                mode = getattr(self.main_window, 'selection_shape_mode', 'rect')
                if mode == 'rect':
                    btn_sel.setIcon(AuraIconFactory.icon_select_rect("#38bdf8"))
                elif mode == 'lasso':
                    btn_sel.setIcon(AuraIconFactory.icon_select_lasso("#38bdf8"))
                elif mode == 'move':
                    btn_sel.setIcon(AuraIconFactory.icon_select_move("#38bdf8"))

    def update_tool_variant(self, tool: str, icon: QIcon, tip: str):
        """Kalem ve vurgulayıcı butonunda son kullanılan türü gösterir."""
        btn = self.buttons.get(tool)
        if btn:
            btn.setIcon(icon)
            btn.setToolTip(tip)

    def _get_popup_for_tool(self, name: str):
        mw = self.main_window
        if not mw:
            return None
        if name == 'pen':
            return getattr(mw, 'pen_popup', None)
        elif name == 'highlighter':
            return getattr(mw, 'hl_popup', None)
        elif name == 'text':
            return getattr(mw, 'text_popup', None)
        elif name == 'eraser':
            return getattr(mw, 'eraser_popup', None)
        elif name == 'selection_tool':
            return getattr(mw, 'selection_popup', None)
        elif name == 'pointer':
            return getattr(mw, 'pointer_popup', None)
        elif name in ('select', 'pan'):
            return getattr(mw, 'cursor_popup', None)
        return None

    def show_popup_for_tool(self, popup, btn):
        if not popup or not btn:
            return

        if getattr(self, '_active_popup', None) and self._active_popup != popup and self._active_popup.isVisible():
            self._active_popup.close()

        self._active_popup = popup
        self.hide_timer.stop()

        if hasattr(popup, 'show_below'):
            popup.show_below(btn)
        else:
            popup.show()

        popup.adjustSize()
        pw = max(popup.width(), popup.sizeHint().width())
        ph = max(popup.height(), popup.sizeHint().height())

        btn_pos = btn.mapToGlobal(QPoint(0, 0)) if hasattr(btn, 'mapToGlobal') else self.mapToGlobal(QPoint(0, 0))
        btn_w = btn.width() if hasattr(btn, 'width') else 40
        btn_h = btn.height() if hasattr(btn, 'height') else 40

        screen = QApplication.screenAt(btn_pos) or QApplication.primaryScreen()
        sgeo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        if self.edge == "left":
            x = btn_pos.x() + btn_w + 8
            y = max(sgeo.top() + 8, min(sgeo.bottom() - ph - 8, btn_pos.y() - 10))
        elif self.edge == "right":
            x = btn_pos.x() - pw - 8
            y = max(sgeo.top() + 8, min(sgeo.bottom() - ph - 8, btn_pos.y() - 10))
        elif self.edge == "top":
            x = max(sgeo.left() + 8, min(sgeo.right() - pw - 8, btn_pos.x() - pw // 2 + btn_w // 2))
            y = btn_pos.y() + btn_h + 8
        else:  # bottom
            x = max(sgeo.left() + 8, min(sgeo.right() - pw - 8, btn_pos.x() - pw // 2 + btn_w // 2))
            y = btn_pos.y() - ph - 8

        popup.move(int(x), int(y))
        popup.raise_()
        popup.activateWindow()

        popup.installEventFilter(self)

    def _on_tool_clicked(self, name):
        if name == 'insert':
            self._show_insert_menu(self.buttons.get('insert', self))
            return

        btn = self.buttons.get(name, self)
        popup = self._get_popup_for_tool(name)

        is_already_active = False
        cur_tool = getattr(self.main_window, 'current_tool', '')
        if name == 'select' and cur_tool == 'select':
            is_already_active = True
        elif name == 'pan' and cur_tool == 'pan':
            is_already_active = True
        elif name == 'selection_tool' and cur_tool in ('selection_tool', 'ruler'):
            is_already_active = True
        elif name == cur_tool:
            is_already_active = True

        if is_already_active and popup:
            if popup.isVisible():
                popup.close()
            else:
                self.show_popup_for_tool(popup, btn)
            return

        if popup and popup.isVisible():
            popup.close()

        if name == 'selection_tool':
            if hasattr(self.main_window, 'set_selection_mode'):
                self.main_window.set_selection_mode(getattr(self.main_window, 'selection_shape_mode', 'rect'))
            else:
                self.main_window.set_tool_state('selection_tool')
        elif name == 'pan':
            if hasattr(self.main_window, 'set_cursor_mode'):
                self.main_window.set_cursor_mode('pan')
            else:
                self.main_window.set_tool_state('pan')
        elif name == 'select':
            if hasattr(self.main_window, 'set_cursor_mode'):
                self.main_window.set_cursor_mode('select')
            else:
                self.main_window.set_tool_state('select')
        else:
            self.main_window.set_tool_state(name)

        self.update_active_tool(name)

    def _on_tool_context_menu(self, name):
        if name == 'insert':
            self._show_insert_menu(self.buttons.get('insert', self))
            return

        btn = self.buttons.get(name, self)
        popup = self._get_popup_for_tool(name)

        if name == 'selection_tool':
            if hasattr(self.main_window, 'set_selection_mode'):
                self.main_window.set_selection_mode(getattr(self.main_window, 'selection_shape_mode', 'rect'))
            else:
                self.main_window.set_tool_state('selection_tool')
        elif name == 'pan':
            if hasattr(self.main_window, 'set_cursor_mode'):
                self.main_window.set_cursor_mode('pan')
            else:
                self.main_window.set_tool_state('pan')
        elif name == 'select':
            if hasattr(self.main_window, 'set_cursor_mode'):
                self.main_window.set_cursor_mode('select')
            else:
                self.main_window.set_tool_state('select')
        else:
            self.main_window.set_tool_state(name)

        self.update_active_tool(name)

        if popup:
            self.show_popup_for_tool(popup, btn)

    def _show_insert_menu(self, btn):
        self.hide_timer.stop()
        mw = self.main_window
        if not mw:
            return

        # Normal ekrandaki hareketli toolbardaki ekle butonunun menüsüyle birebir aynı menü
        menu = getattr(getattr(mw, 'btn_insert', None), 'menu', lambda: None)()
        if not menu:
            menu = QMenu(self)
            menu.setStyleSheet("""
                QMenu {
                    background-color: #1f1f23;
                    color: #f1f5f9;
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 10px;
                    padding: 6px 4px;
                }
                QMenu::item {
                    padding: 8px 22px 8px 14px;
                    border-radius: 6px;
                    font-size: 13px;
                    font-weight: 500;
                    margin: 1px 4px;
                }
                QMenu::item:selected {
                    background-color: rgba(255, 255, 255, 0.08);
                    color: #ffffff;
                }
                QMenu::separator {
                    height: 1px;
                    background-color: rgba(255, 255, 255, 0.1);
                    margin: 4px 10px;
                }
            """)
            menu.addAction(AuraIconFactory.icon_menu_voice_recording(), "  " + LanguageManager.tr("insert_voice_recording"), mw.show_insert_audio_dialog)
            menu.addSeparator()
            menu.addAction(AuraIconFactory.icon_menu_image(), "  " + LanguageManager.tr("insert_image"), lambda: mw.show_insert_image_dialog(default_tab=0))
            menu.addAction(AuraIconFactory.icon_menu_camera(), "  " + LanguageManager.tr("insert_camera"), mw.show_insert_video_dialog)
            menu.addAction(AuraIconFactory.icon_menu_audio(), "  " + LanguageManager.tr("insert_audio_file"), mw.show_insert_audio_file_picker)
            menu.addAction(AuraIconFactory.icon_menu_drawing(), "  " + LanguageManager.tr("insert_drawing"), mw.show_insert_emoji_dialog)
            menu.addAction(AuraIconFactory.icon_menu_table(), "  " + LanguageManager.tr("insert_table"), mw.show_insert_table_dialog)

        # Menü konumunu kenar yönüne göre konumlandır
        menu.adjustSize()
        hint = menu.sizeHint()
        btn_pos = btn.mapToGlobal(QPoint(0, 0)) if hasattr(btn, 'mapToGlobal') else self.mapToGlobal(QPoint(0, 0))
        win_w = max(100, mw.width())
        win_h = max(100, mw.height())

        if self.edge == "left":
            x = btn_pos.x() + (btn.width() if hasattr(btn, 'width') else 40) + 6
            y = max(10, min(win_h - hint.height() - 10, btn_pos.y()))
        elif self.edge == "right":
            x = btn_pos.x() - hint.width() - 6
            y = max(10, min(win_h - hint.height() - 10, btn_pos.y()))
        elif self.edge == "top":
            x = max(10, min(win_w - hint.width() - 10, btn_pos.x()))
            y = btn_pos.y() + (btn.height() if hasattr(btn, 'height') else 40) + 6
        else:  # bottom
            x = max(10, min(win_w - hint.width() - 10, btn_pos.x()))
            y = btn_pos.y() - hint.height() - 6

        try:
            menu.aboutToHide.disconnect()
        except Exception:
            pass
        menu.aboutToHide.connect(lambda: self.hide_timer.start(2500))
        menu.exec(QPoint(int(x), int(y)))

    def _on_exit_fullscreen(self):
        if self.main_window.isFullScreen():
            self.main_window.toggle_fullscreen()

    def get_target_coords(self, visible=True):
        win_w = self.main_window.width()
        win_h = self.main_window.height()
        w = self.width()
        h = self.height()
        offset_ratio = getattr(self, 'edge_offset_ratio', 0.5)

        if self.edge == "left":
            x = 16 if visible else (-w - 10)
            y = max(16, min(win_h - h - 16, int(win_h * offset_ratio - h / 2.0)))
        elif self.edge == "right":
            x = (win_w - w - 16) if visible else (win_w + 10)
            y = max(16, min(win_h - h - 16, int(win_h * offset_ratio - h / 2.0)))
        elif self.edge == "top":
            x = max(16, min(win_w - w - 16, int(win_w * offset_ratio - w / 2.0)))
            y = 16 if visible else (-h - 10)
        else: # bottom
            x = max(16, min(win_w - w - 16, int(win_w * offset_ratio - w / 2.0)))
            y = (win_h - h - 16) if visible else (win_h + 10)

        return QPoint(int(x), int(y))

    def slide_in(self):
        if self._is_dragging:
            return
        self.hide_timer.stop()
        target_pos = self.get_target_coords(visible=True)
        self.show()
        self.raise_()
        self.anim.stop()
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        if not self.isVisible() or not self.is_slid_in:
            win_w = self.main_window.width()
            win_h = self.main_window.height()
            w = self.width()
            h = self.height()
            if self.edge == "left":
                start_x = -w if self.x() > win_w // 2 else self.x()
                start_pos = QPoint(int(start_x), target_pos.y())
            elif self.edge == "right":
                start_x = win_w + 10 if self.x() < win_w // 2 else self.x()
                start_pos = QPoint(int(start_x), target_pos.y())
            elif self.edge == "top":
                start_y = -h if self.y() > win_h // 2 else self.y()
                start_pos = QPoint(target_pos.x(), int(start_y))
            else: # bottom
                start_y = win_h + 10 if self.y() < win_h // 2 else self.y()
                start_pos = QPoint(target_pos.x(), int(start_y))
            self.anim.setStartValue(start_pos)
        else:
            self.anim.setStartValue(self.pos())

        self.anim.setEndValue(target_pos)
        self.anim.start()
        self.is_slid_in = True

    def slide_out(self):
        if self._is_dragging:
            return
        self.hide_timer.stop()
        target_pos = self.get_target_coords(visible=False)
        self.anim.stop()
        self.anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(target_pos)
        self.anim.start()
        self.is_slid_in = False

    def reposition(self):
        if self._is_dragging:
            return
        target_pos = self.get_target_coords(visible=self.is_slid_in)
        self.move(target_pos)

    def enterEvent(self, event):
        self.hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not getattr(self, '_is_dragging', False):
            self.hide_timer.start()
        super().leaveEvent(event)

    def show_fullscreen_mode(self):
        self.update_active_tool(self.main_window.current_tool)
        self.slide_in()
        self.hide_timer.start(3500)

    def hide_fullscreen_mode(self):
        if getattr(self, '_active_popup', None) and self._active_popup.isVisible():
            self._active_popup.close()
            self._active_popup = None
        self.hide_timer.stop()
        self.anim.stop()
        self.hide()
        self.is_slid_in = False
        self.move(-self.width() - 80, -self.height() - 80)


class FullscreenReadingHUD(QFrame):
    """
    Tam ekran modunda ekranın alt ortasında veya kullanıcının sürüklediği serbest konumda süzülen,
    sayfa çevirme denetimleri (ilk, önceki, sayfa no, sonraki, son),
    sayfa görünüm modları (tekli, çift sayfa),
    okuma renk modları (açık, gece, sepya) ve sığdırma araçlarını barındıran,
    sürüklenebilir (drag-and-drop), fare yaklaştığında kayarak açılan ve
    kullanıcı etkileşimi kesildiğinde kendiliğinden gizlenen modern panel.
    """
    STYLE_NORMAL = ""
    STYLE_DRAGGING = ""

    def __init__(self, main_window):
        super().__init__(main_window)
        self.setObjectName("FullscreenReadingHUD")
        self.main_window = main_window
        self.is_slid_in = False

        settings = QSettings("AuraPDF", "PDFViewer")
        current_th = settings.value("app_theme", "gray")
        if current_th in ("light", "dark"):
            current_th = "gray"
        self.apply_theme(current_th)

        # Gölge efekti
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 6)
        self.setGraphicsEffect(shadow)

        self.box_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.box_layout.setContentsMargins(12, 6, 12, 6)
        self.box_layout.setSpacing(6)

        self.separators = []

        def _add_sep():
            sep = QFrame(self)
            sep.setFrameShape(QFrame.Shape.NoFrame)
            sep.setFixedSize(1, 20)
            sep.setStyleSheet("border: none; background-color: rgba(255, 255, 255, 0.18);")
            self.box_layout.addWidget(sep)
            self.separators.append(sep)

        # 0. Sürükle-Bırak Tutamacı (Grip)
        self.grip = FullscreenToolbarGrip(self)
        self.grip.set_orientation(is_horizontal=True)
        self.grip.setToolTip(LanguageManager.tr("hud_drag_hint"))
        self.box_layout.addWidget(self.grip)

        _add_sep()

        # 1. Sayfa Çevirme & Gezinti
        self.btn_first = QToolButton(self)
        self.btn_first.setIcon(AuraIconFactory.icon_first_page())
        self.btn_first.setToolTip(LanguageManager.tr("fs_hud_first_page"))
        self.btn_first.setFixedSize(34, 34)
        self.btn_first.clicked.connect(self._go_first)
        self.box_layout.addWidget(self.btn_first)

        self.btn_prev = QToolButton(self)
        self.btn_prev.setIcon(AuraIconFactory.icon_move_left())
        self.btn_prev.setToolTip(LanguageManager.tr("fs_hud_prev_page"))
        self.btn_prev.setFixedSize(34, 34)
        self.btn_prev.clicked.connect(self._go_prev)
        self.box_layout.addWidget(self.btn_prev)

        # Sayfa kutusu
        self.page_box = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.page_box.setSpacing(4)
        self.page_box.setContentsMargins(2, 0, 2, 0)

        self.txt_page = QLineEdit(self)
        self.txt_page.setObjectName("HUDPageInput")
        self.txt_page.setFixedWidth(40)
        self.txt_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.txt_page.setText("1")
        self.txt_page.setValidator(QIntValidator(1, 99999, self))
        self.txt_page.returnPressed.connect(self._on_page_submitted)
        self.page_box.addWidget(self.txt_page)

        self.lbl_total = QLabel("/ 1", self)
        self.page_box.addWidget(self.lbl_total)
        self.box_layout.addLayout(self.page_box)

        self.btn_next = QToolButton(self)
        self.btn_next.setIcon(AuraIconFactory.icon_move_right())
        self.btn_next.setToolTip(LanguageManager.tr("fs_hud_next_page"))
        self.btn_next.setFixedSize(34, 34)
        self.btn_next.clicked.connect(self._go_next)
        self.box_layout.addWidget(self.btn_next)

        self.btn_last = QToolButton(self)
        self.btn_last.setIcon(AuraIconFactory.icon_last_page())
        self.btn_last.setToolTip(LanguageManager.tr("fs_hud_last_page"))
        self.btn_last.setFixedSize(34, 34)
        self.btn_last.clicked.connect(self._go_last)
        self.box_layout.addWidget(self.btn_last)

        _add_sep()

        # 2. Sayfa Görünüm Modları (Tekli / İkili)
        self.btn_single = QToolButton(self)
        self.btn_single.setIcon(AuraIconFactory.icon_view_single())
        self.btn_single.setToolTip(LanguageManager.tr("view_mode_single"))
        self.btn_single.setCheckable(True)
        self.btn_single.setFixedSize(34, 34)
        self.btn_single.clicked.connect(lambda: self._set_page_view_mode("single"))
        self.box_layout.addWidget(self.btn_single)

        self.btn_double = QToolButton(self)
        self.btn_double.setIcon(AuraIconFactory.icon_view_double())
        self.btn_double.setToolTip(LanguageManager.tr("view_mode_double"))
        self.btn_double.setCheckable(True)
        self.btn_double.setFixedSize(34, 34)
        self.btn_double.clicked.connect(lambda: self._set_page_view_mode("double"))
        self.box_layout.addWidget(self.btn_double)

        _add_sep()

        # 3. Okuma Renk Modları (Gündüz, Gece, Sepya)
        self.btn_color_light = QToolButton(self)
        self.btn_color_light.setIcon(AuraIconFactory.icon_reading_mode())
        self.btn_color_light.setToolTip(LanguageManager.tr("reading_mode_normal"))
        self.btn_color_light.setCheckable(True)
        self.btn_color_light.setFixedSize(34, 34)
        self.btn_color_light.clicked.connect(lambda: self._set_reading_color("normal"))
        self.box_layout.addWidget(self.btn_color_light)

        self.btn_color_dark = QToolButton(self)
        self.btn_color_dark.setIcon(AuraIconFactory.icon_reading_dark())
        self.btn_color_dark.setToolTip(LanguageManager.tr("reading_mode_dark"))
        self.btn_color_dark.setCheckable(True)
        self.btn_color_dark.setFixedSize(34, 34)
        self.btn_color_dark.clicked.connect(lambda: self._set_reading_color("dark"))
        self.box_layout.addWidget(self.btn_color_dark)

        self.btn_color_sepia = QToolButton(self)
        self.btn_color_sepia.setIcon(AuraIconFactory.icon_reading_sepia())
        self.btn_color_sepia.setToolTip(LanguageManager.tr("reading_mode_sepia"))
        self.btn_color_sepia.setCheckable(True)
        self.btn_color_sepia.setFixedSize(34, 34)
        self.btn_color_sepia.clicked.connect(lambda: self._set_reading_color("sepia"))
        self.box_layout.addWidget(self.btn_color_sepia)

        _add_sep()

        # 4. Sığdırma Butonları (Genişlik & Sayfa)
        self.btn_fit_width = QToolButton(self)
        self.btn_fit_width.setIcon(AuraIconFactory.icon_fit_width())
        self.btn_fit_width.setToolTip(LanguageManager.tr("fit_to_width"))
        self.btn_fit_width.setFixedSize(34, 34)
        self.btn_fit_width.clicked.connect(self._fit_width)
        self.box_layout.addWidget(self.btn_fit_width)

        self.btn_fit_page = QToolButton(self)
        self.btn_fit_page.setIcon(AuraIconFactory.icon_fit_page())
        self.btn_fit_page.setToolTip(LanguageManager.tr("fit_to_page"))
        self.btn_fit_page.setFixedSize(34, 34)
        self.btn_fit_page.clicked.connect(self._fit_page)
        self.box_layout.addWidget(self.btn_fit_page)

        _add_sep()

        # 5. Kapat / Gizle Butonu
        self.btn_close = QToolButton(self)
        self.btn_close.setIcon(AuraIconFactory.icon_close())
        self.btn_close.setToolTip(LanguageManager.tr("fs_hud_hide"))
        self.btn_close.setFixedSize(30, 30)
        self.btn_close.clicked.connect(self.slide_out)
        self.box_layout.addWidget(self.btn_close)

        # Sürükleme durumu ve kenar yönetimi
        self._is_dragging = False
        self._drag_start_pos = None
        self._drag_start_panel_pos = None
        self._drag_target_button = None

        settings = QSettings("AuraPDF", "PDFViewer")
        edge = settings.value("fullscreen_hud_edge", "bottom", type=str)
        if edge not in ("left", "right", "top", "bottom"):
            edge = "bottom"
        self.edge = edge
        self.edge_offset_ratio = settings.value("fullscreen_hud_offset", 0.5, type=float)
        self._apply_edge_layout(self.edge)

        # Olay filtresi: panel, tutamaç ve butonlardan sürüklemeyi yakalar
        self.installEventFilter(self)
        self.grip.installEventFilter(self)
        for w in (self.btn_first, self.btn_prev, self.btn_next, self.btn_last,
                  self.btn_single, self.btn_double, self.btn_color_light,
                  self.btn_color_dark, self.btn_color_sepia, self.btn_fit_width,
                  self.btn_fit_page, self.btn_close, self.lbl_total):
            w.installEventFilter(self)

        # Animasyon & Zamanlayıcı
        self.anim = QPropertyAnimation(self, b"pos", self)
        enable_anim = settings.value("enable_animations", True, type=bool)
        self.anim.setDuration(240 if enable_anim else 0)
        self.anim.finished.connect(self._on_anim_finished)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.setInterval(2800)
        self.hide_timer.timeout.connect(self.slide_out)

        self.hide()

    def apply_theme(self, theme_name: str = "gray", spec: Optional[dict] = None):
        if theme_name in ("light", "dark", "navy"):
            theme_name = "gray"
        if not spec:
            from src.ui.popups import POPUP_THEME_SPECS
            spec = POPUP_THEME_SPECS.get(theme_name, POPUP_THEME_SPECS.get("gray", {}))

        tb_bg = spec.get("tb_bg", "#1c1c1c")
        tb_border = spec.get("tb_border", "#404040")
        accent = spec.get("accent", "#388bfd")
        btn_hover = spec.get("btn_hover", "rgba(255, 255, 255, 0.16)")
        text = spec.get("main_text", "#f8fafc")

        self.STYLE_NORMAL = f"""
            QFrame#FullscreenReadingHUD {{
                background-color: {tb_bg};
                border: 1px solid {tb_border};
                border-radius: 18px;
            }}
            QToolButton {{
                background-color: transparent;
                border: none;
                border-radius: 8px;
                padding: 6px;
                color: {text};
            }}
            QToolButton:hover {{
                background-color: {btn_hover};
            }}
            QToolButton:checked {{
                background-color: {accent};
                border: 1px solid {accent};
            }}
            QToolButton:disabled {{
                opacity: 0.35;
            }}
            QLineEdit#HUDPageInput {{
                background-color: rgba(255, 255, 255, 0.12);
                color: {text};
                border: 1px solid {tb_border};
                border-radius: 6px;
                padding: 2px 4px;
                font-weight: 700;
                font-size: 13px;
            }}
            QLineEdit#HUDPageInput:focus {{
                border: 1px solid {accent};
                background-color: rgba(255, 255, 255, 0.22);
            }}
            QLabel {{
                color: {text};
                font-weight: 600;
                font-size: 13px;
            }}
        """

        self.STYLE_DRAGGING = f"""
            QFrame#FullscreenReadingHUD {{
                background-color: {tb_bg};
                border: 1.5px solid {accent};
                border-radius: 18px;
            }}
            QToolButton {{
                background-color: transparent;
                border: none;
                border-radius: 8px;
                padding: 6px;
                color: {text};
            }}
            QToolButton:hover {{
                background-color: {btn_hover};
            }}
            QToolButton:checked {{
                background-color: {accent};
                border: 1px solid {accent};
            }}
            QToolButton:disabled {{
                opacity: 0.35;
            }}
            QLineEdit#HUDPageInput {{
                background-color: rgba(255, 255, 255, 0.12);
                color: {text};
                border: 1px solid {accent};
                border-radius: 6px;
                padding: 2px 4px;
                font-weight: 700;
                font-size: 13px;
            }}
            QLineEdit#HUDPageInput:focus {{
                border: 1px solid {accent};
                background-color: rgba(255, 255, 255, 0.22);
            }}
            QLabel {{
                color: {text};
                font-weight: 600;
                font-size: 13px;
            }}
        """

        checked_css = get_checked_tool_css(theme_name)
        self.STYLE_NORMAL += checked_css
        self.STYLE_DRAGGING += checked_css
        self.setStyleSheet(self.STYLE_DRAGGING if getattr(self, '_is_dragging', False) else self.STYLE_NORMAL)
        for sep in getattr(self, 'separators', []):
            sep.setStyleSheet(f"border: none; background-color: {tb_border};")

    def _go_first(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if tab_doc and tab_doc.doc and len(tab_doc.doc) > 0:
            tab_doc.go_to_page(0)
            self.update_state()

    def _go_prev(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if tab_doc and tab_doc.doc and len(tab_doc.doc) > 0:
            target = max(0, tab_doc.current_page_idx - 1)
            tab_doc.go_to_page(target)
            self.update_state()

    def _go_next(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if tab_doc and tab_doc.doc and len(tab_doc.doc) > 0:
            target = min(len(tab_doc.doc) - 1, tab_doc.current_page_idx + 1)
            tab_doc.go_to_page(target)
            self.update_state()

    def _go_last(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if tab_doc and tab_doc.doc and len(tab_doc.doc) > 0:
            tab_doc.go_to_page(len(tab_doc.doc) - 1)
            self.update_state()

    def _on_page_submitted(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if tab_doc and tab_doc.doc and len(tab_doc.doc) > 0:
            val = self.txt_page.text().strip()
            if val.isdigit():
                target = max(0, min(len(tab_doc.doc) - 1, int(val) - 1))
                tab_doc.go_to_page(target)
                self.update_state()

    def _set_page_view_mode(self, mode: str):
        if hasattr(self.main_window, 'set_page_view_mode'):
            self.main_window.set_page_view_mode(mode)
        self.update_state()

    def _set_reading_color(self, mode: str):
        if hasattr(self.main_window, 'set_reading_color_mode'):
            self.main_window.set_reading_color_mode(mode)
        self.update_state()

    def _fit_width(self):
        if hasattr(self.main_window, 'fit_to_width'):
            self.main_window.fit_to_width()

    def _fit_page(self):
        if hasattr(self.main_window, 'fit_to_page'):
            self.main_window.fit_to_page()

    def update_state(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc or len(tab_doc.doc) == 0:
            self.txt_page.setText("1")
            self.lbl_total.setText("/ 1")
            self.btn_first.setEnabled(False)
            self.btn_prev.setEnabled(False)
            self.btn_next.setEnabled(False)
            self.btn_last.setEnabled(False)
            return

        curr = tab_doc.current_page_idx
        total = len(tab_doc.doc)
        if not self.txt_page.hasFocus():
            self.txt_page.setText(str(curr + 1))
        self.lbl_total.setText(f"/ {total}")

        self.btn_first.setEnabled(curr > 0)
        self.btn_prev.setEnabled(curr > 0)
        self.btn_next.setEnabled(curr < total - 1)
        self.btn_last.setEnabled(curr < total - 1)

        # View mode durumu
        vm = getattr(tab_doc, 'page_view_mode', 'single')
        self.btn_single.blockSignals(True)
        self.btn_double.blockSignals(True)
        self.btn_single.setChecked(vm == 'single')
        self.btn_double.setChecked(vm == 'double')
        self.btn_single.blockSignals(False)
        self.btn_double.blockSignals(False)

        # Okuma rengi durumu
        rc = getattr(tab_doc, 'reading_color_mode', 'normal')
        self.btn_color_light.blockSignals(True)
        self.btn_color_dark.blockSignals(True)
        self.btn_color_sepia.blockSignals(True)
        self.btn_color_light.setChecked(rc == 'normal')
        self.btn_color_dark.setChecked(rc == 'dark')
        self.btn_color_sepia.setChecked(rc == 'sepia')
        self.btn_color_light.blockSignals(False)
        self.btn_color_dark.blockSignals(False)
        self.btn_color_sepia.blockSignals(False)

    def _apply_edge_layout(self, edge: str):
        self.edge = edge
        is_horiz = edge in ('top', 'bottom')
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        if is_horiz:
            self.box_layout.setDirection(QBoxLayout.Direction.LeftToRight)
            self.box_layout.setContentsMargins(12, 6, 12, 6)
            self.grip.set_orientation(is_horizontal=True)
            self.page_box.setDirection(QBoxLayout.Direction.LeftToRight)
            self.txt_page.setFixedWidth(40)
            self.lbl_total.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
            for sep in getattr(self, 'separators', []):
                sep.setFixedSize(1, 20)
            self.setFixedHeight(54)
        else:
            self.box_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            self.box_layout.setContentsMargins(6, 12, 6, 12)
            self.grip.set_orientation(is_horizontal=False)
            self.page_box.setDirection(QBoxLayout.Direction.TopToBottom)
            self.txt_page.setFixedWidth(34)
            self.lbl_total.setAlignment(Qt.AlignmentFlag.AlignCenter)
            for sep in getattr(self, 'separators', []):
                sep.setFixedSize(20, 1)
            self.setFixedWidth(54)
        self.adjustSize()

    def set_edge(self, edge: str):
        if edge not in ("left", "right", "top", "bottom"):
            return
        if hasattr(self.main_window, 'ensure_distinct_fullscreen_edges'):
            self.main_window.ensure_distinct_fullscreen_edges(self, edge)
        self._apply_edge_layout(edge)
        settings = QSettings("AuraPDF", "PDFViewer")
        settings.setValue("fullscreen_hud_edge", self.edge)
        settings.setValue("fullscreen_hud_offset", self.edge_offset_ratio)
        self.slide_in()
        self.hide_timer.start(3500)

    def get_target_coords(self, visible=True) -> QPoint:
        self.adjustSize()
        w = max(54, self.width())
        h = max(54, self.height())
        win_w = max(100, self.main_window.width())
        win_h = max(100, self.main_window.height())
        offset_ratio = getattr(self, 'edge_offset_ratio', 0.5)

        if self.edge == "left":
            x = 16 if visible else (-w - 10)
            y = max(16, min(win_h - h - 16, int(win_h * offset_ratio - h / 2.0)))
        elif self.edge == "right":
            x = (win_w - w - 16) if visible else (win_w + 10)
            y = max(16, min(win_h - h - 16, int(win_h * offset_ratio - h / 2.0)))
        elif self.edge == "top":
            x = max(16, min(win_w - w - 16, int(win_w * offset_ratio - w / 2.0)))
            y = 16 if visible else (-h - 10)
        else: # bottom
            x = max(16, min(win_w - w - 16, int(win_w * offset_ratio - w / 2.0)))
            y = (win_h - h - 16) if visible else (win_h + 10)

        return QPoint(int(x), int(y))

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, 'globalPosition') else event.globalPos()
                self._drag_start_panel_pos = self.pos()
                self._is_dragging = False
                self._drag_target_button = watched if isinstance(watched, QToolButton) else None
        elif event.type() == QEvent.Type.MouseMove:
            if self._drag_start_pos and (event.buttons() & Qt.MouseButton.LeftButton):
                cur_pos = event.globalPosition().toPoint() if hasattr(event, 'globalPosition') else event.globalPos()
                diff = cur_pos - self._drag_start_pos
                if not self._is_dragging and diff.manhattanLength() > 6:
                    self._is_dragging = True
                    self.hide_timer.stop()
                    self.anim.stop()
                    self.setStyleSheet(self.STYLE_DRAGGING)
                    if self._drag_target_button:
                        self._drag_target_button.setDown(False)
                if self._is_dragging:
                    win_w = max(100, self.main_window.width())
                    win_h = max(100, self.main_window.height())
                    new_x = self._drag_start_panel_pos.x() + diff.x()
                    new_y = self._drag_start_panel_pos.y() + diff.y()
                    clamped_x = max(0, min(win_w - self.width(), new_x))
                    clamped_y = max(0, min(win_h - self.height(), new_y))
                    self.move(int(clamped_x), int(clamped_y))
                    return True
        elif event.type() == QEvent.Type.MouseButtonRelease:
            if self._is_dragging:
                self._finish_drag()
                return True
            self._drag_start_pos = None
            self._drag_target_button = None
        elif event.type() == QEvent.Type.MouseButtonDblClick:
            if watched in (self, self.grip):
                self.reset_to_center()
                return True
        return super().eventFilter(watched, event)

    def _finish_drag(self):
        self._is_dragging = False
        self._drag_start_pos = None
        self._drag_target_button = None
        self.setStyleSheet(self.STYLE_NORMAL)

        win_w = max(1, self.main_window.width())
        win_h = max(1, self.main_window.height())
        center_x = self.x() + self.width() / 2.0
        center_y = self.y() + self.height() / 2.0

        norm_left = center_x / win_w
        norm_right = 1.0 - norm_left
        norm_top = center_y / win_h
        norm_bottom = 1.0 - norm_top

        min_norm = min(norm_left, norm_right, norm_top, norm_bottom)
        if min_norm == norm_top:
            new_edge = 'top'
            self.edge_offset_ratio = max(0.08, min(0.92, center_x / float(win_w)))
        elif min_norm == norm_bottom:
            new_edge = 'bottom'
            self.edge_offset_ratio = max(0.08, min(0.92, center_x / float(win_w)))
        elif min_norm == norm_left:
            new_edge = 'left'
            self.edge_offset_ratio = max(0.08, min(0.92, center_y / float(win_h)))
        else:
            new_edge = 'right'
            self.edge_offset_ratio = max(0.08, min(0.92, center_y / float(win_h)))

        settings = QSettings("AuraPDF", "PDFViewer")
        settings.setValue("fullscreen_hud_offset", self.edge_offset_ratio)
        self.set_edge(new_edge)

    def reset_to_center(self):
        self.edge_offset_ratio = 0.5
        settings = QSettings("AuraPDF", "PDFViewer")
        settings.setValue("fullscreen_hud_offset", 0.5)
        self.slide_in()

    def reset_to_default_pos(self):
        self.edge_offset_ratio = 0.5
        self.set_edge("bottom")

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e1e24;
                color: #f1f5f9;
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #388bfd;
            }
        """)
        menu_dock = menu.addMenu(LanguageManager.tr("fs_dock_position"))
        for edge_key, label_key in [('left', 'fs_dock_left'), ('right', 'fs_dock_right'), ('top', 'fs_dock_top'), ('bottom', 'fs_dock_bottom')]:
            act = menu_dock.addAction(LanguageManager.tr(label_key))
            act.setCheckable(True)
            act.setChecked(self.edge == edge_key)
            act.triggered.connect(lambda chk=False, ek=edge_key: self.set_edge(ek))
        menu.addSeparator()
        act_center = menu.addAction(AuraIconFactory.icon_refresh(), LanguageManager.tr("fs_center_position"))
        act_center.triggered.connect(self.reset_to_center)
        act_reset = menu.addAction(AuraIconFactory.icon_refresh(), LanguageManager.tr("hud_reset_pos"))
        act_reset.triggered.connect(self.reset_to_default_pos)
        menu.exec(event.globalPos())

    def slide_in(self):
        if not self.main_window.isFullScreen():
            return
        if self._is_dragging:
            return
        self.hide_timer.stop()
        self.update_state()
        self.adjustSize()
        target_pos = self.get_target_coords(visible=True)
        self.show()
        self.raise_()
        self.anim.stop()
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        if not self.isVisible() or not self.is_slid_in:
            win_w = self.main_window.width()
            win_h = self.main_window.height()
            w = self.width()
            h = self.height()
            if self.edge == "left":
                start_x = -w if self.x() > win_w // 2 else self.x()
                start_pos = QPoint(int(start_x), target_pos.y())
            elif self.edge == "right":
                start_x = win_w + 10 if self.x() < win_w // 2 else self.x()
                start_pos = QPoint(int(start_x), target_pos.y())
            elif self.edge == "top":
                start_y = -h if self.y() > win_h // 2 else self.y()
                start_pos = QPoint(target_pos.x(), int(start_y))
            else: # bottom
                start_y = win_h + 10 if self.y() < win_h // 2 else self.y()
                start_pos = QPoint(target_pos.x(), int(start_y))
            self.anim.setStartValue(start_pos)
        else:
            self.anim.setStartValue(self.pos())

        self.anim.setEndValue(target_pos)
        self.anim.start()
        self.is_slid_in = True
        self.hide_timer.start(3500)

    def _on_anim_finished(self):
        if not self.is_slid_in:
            self.hide()

    def slide_out(self):
        if not self.isVisible() or not self.is_slid_in:
            return
        if self._is_dragging:
            return
        self.hide_timer.stop()
        self.is_slid_in = False
        target_pos = self.get_target_coords(visible=False)
        if self.anim.duration() == 0:
            self.move(target_pos)
            self.hide()
            return
        self.anim.stop()
        self.anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(target_pos)
        self.anim.start()

    def hide_fullscreen_mode(self):
        self.hide_timer.stop()
        self.anim.stop()
        self.is_slid_in = False
        self.hide()

    def reposition(self):
        # Görünmüyorsa veya kullanıcı sürüklüyorsa konumu değiştirme
        if not self.isVisible() or getattr(self, '_is_dragging', False):
            return
        target_pos = self.get_target_coords(visible=self.is_slid_in)
        self.move(target_pos)

    def enterEvent(self, event):
        self.hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.is_slid_in and self.main_window.isFullScreen() and not self._is_dragging:
            self.hide_timer.start(1800)
        super().leaveEvent(event)


# --- 10. SOL ÇOK SEKMELİ YAN PANEL (THUMBNAILS, BOOKMARKS & ATTACHMENTS DOCK) ---
class EmptyThumbsWidget(QWidget):
    def __init__(self, dock, parent=None):
        super().__init__(parent)
        self.dock = dock

    def contextMenuEvent(self, event):
        self.dock._show_thumbnails_context_menu(event.pos(), source_widget=self)
        event.accept()


class DockAttachmentsListWidget(QListWidget):
    """
    ThumbnailsDock ekler listesi için klavye olaylarını yakalayan liste bileşeni.
    Delete ve Backspace tuşlarıyla seçili eklerin doğrudan silinmesini sağlar.
    """
    def __init__(self, dock_parent=None):
        super().__init__(dock_parent)
        self.dock_parent = dock_parent

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            if self.dock_parent and hasattr(self.dock_parent, '_delete_selected_attachments'):
                self.dock_parent._delete_selected_attachments()
                event.accept()
                return
        super().keyPressEvent(event)


class ThumbnailsDock(QDockWidget):
    def __init__(self, main_window):
        super().__init__(LanguageManager.tr("dock_title"), main_window)
        self.main_window = main_window
        self.is_loaded = False
        self._current_tab_doc = None
        self._rendered_pages = set()
        self._render_queue = []
        self._raw_thumb_images = {}
        self._loading_bookmarks = False
        self._bookmarked_pages_cache = None

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self._process_render_queue)

        self.setStyleSheet("""
            QDockWidget { color: #f0f0f0; background: #1c1c1e; font-size: 12px; }
            QDockWidget::title { background: #242426; padding: 6px 10px; text-align: left; font-weight: 600; }
            QWidget#SidebarHeader { background: #202022; border-bottom: 1px solid #2d2d30; }
            QToolButton.SidebarTab {
                background: transparent;
                color: #94a3b8;
                border: none;
                border-radius: 5px;
                padding: 4px 6px;
                font-size: 11px;
                font-weight: 500;
            }
            QToolButton.SidebarTab:hover {
                background: rgba(255, 255, 255, 0.08);
                color: #f1f5f9;
            }
            QToolButton.SidebarTab:checked {
                background: #232d3d;
                color: #38bdf8;
                font-weight: 600;
            }
            QListWidget, QTreeWidget {
                background-color: #18181a;
                border: none;
                color: #e2e8f0;
            }
            QListWidget::item {
                background-color: #242428;
                border: 1px solid #323238;
                border-radius: 5px;
                padding: 5px;
                margin: 3px 5px;
                color: #cbd5e1;
            }
            QListWidget::item:hover {
                background-color: #2c2c32;
                border-color: #4b5563;
            }
            QListWidget::item:selected {
                background-color: #1e3a5f;
                border: 1.5px solid #38bdf8;
                color: #ffffff;
                font-weight: bold;
            }
            QTreeWidget::item {
                padding: 5px 6px;
                margin: 2px 4px;
                border-radius: 4px;
                color: #cbd5e1;
            }
            QTreeWidget::item:hover {
                background-color: #26262b;
                color: #ffffff;
            }
            QTreeWidget::item:selected {
                background-color: #1e3a5f;
                color: #38bdf8;
                font-weight: bold;
            }
            QTreeWidget QLineEdit {
                background-color: #27272a;
                color: #ffffff;
                border: 1.5px solid #0284c7;
                border-radius: 4px;
                padding: 2px 5px;
                selection-background-color: #0369a1;
                selection-color: #ffffff;
                font-size: 12px;
            }
        """)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Apple tarzı segmented kontrol çubuğu
        self.header_bar = QWidget()
        self.header_bar.setObjectName("SidebarHeader")
        self.header_bar.setFixedHeight(34)
        h_layout = QHBoxLayout(self.header_bar)
        h_layout.setContentsMargins(4, 3, 4, 3)
        h_layout.setSpacing(3)

        self.btn_tab_thumbs = QToolButton()
        self.btn_tab_thumbs.setProperty("class", "SidebarTab")
        self.btn_tab_thumbs.setIcon(AuraIconFactory.icon_thumbnails())
        self.btn_tab_thumbs.setText(" " + LanguageManager.tr("sidebar_thumbnails"))
        self.btn_tab_thumbs.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_tab_thumbs.setCheckable(True)
        self.btn_tab_thumbs.setChecked(True)
        self.btn_tab_thumbs.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_tab_bookmarks = QToolButton()
        self.btn_tab_bookmarks.setProperty("class", "SidebarTab")
        self.btn_tab_bookmarks.setIcon(AuraIconFactory.icon_bookmark())
        self.btn_tab_bookmarks.setText(" " + LanguageManager.tr("sidebar_bookmarks"))
        self.btn_tab_bookmarks.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_tab_bookmarks.setCheckable(True)
        self.btn_tab_bookmarks.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_tab_attachments = QToolButton()
        self.btn_tab_attachments.setProperty("class", "SidebarTab")
        self.btn_tab_attachments.setIcon(AuraIconFactory.icon_attachment())
        self.btn_tab_attachments.setText(" " + LanguageManager.tr("sidebar_attachments"))
        self.btn_tab_attachments.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_tab_attachments.setCheckable(True)
        self.btn_tab_attachments.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_tab_comments = QToolButton()
        self.btn_tab_comments.setProperty("class", "SidebarTab")
        self.btn_tab_comments.setIcon(AuraIconFactory.icon_comments())
        self.btn_tab_comments.setText(" " + LanguageManager.tr("sidebar_comments"))
        self.btn_tab_comments.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_tab_comments.setCheckable(True)
        self.btn_tab_comments.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_tab_thumbs.clicked.connect(lambda: self.switch_view(0))
        self.btn_tab_bookmarks.clicked.connect(lambda: self.switch_view(1))
        self.btn_tab_attachments.clicked.connect(lambda: self.switch_view(2))
        self.btn_tab_comments.clicked.connect(lambda: self.switch_view(3))

        h_layout.addWidget(self.btn_tab_thumbs, 1)
        h_layout.addWidget(self.btn_tab_bookmarks, 1)
        h_layout.addWidget(self.btn_tab_attachments, 1)
        h_layout.addWidget(self.btn_tab_comments, 1)
        layout.addWidget(self.header_bar)

        # Görünüm katmanları (Stacked Widget)
        self.stacked = QStackedWidget()

        # 0: Küçük Resimler (Thumbnails) ve Boş Durum
        box_thumbs = QWidget()
        l_thumbs = QVBoxLayout(box_thumbs)
        l_thumbs.setContentsMargins(0, 0, 0, 0)
        l_thumbs.setSpacing(0)

        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(100, 140))
        self.list_widget.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.setAcceptDrops(True)
        self.list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list_widget.model().rowsMoved.connect(self._on_pages_reordered)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_thumbnails_context_menu)
        self.list_widget.setMouseTracking(True)
        self.list_widget.viewport().setMouseTracking(True)
        self.list_widget.installEventFilter(self)
        self.list_widget.viewport().installEventFilter(self)
        l_thumbs.addWidget(self.list_widget)

        # Boş Durum (Hiçbir PDF açık değilken)
        self.empty_thumbs_widget = EmptyThumbsWidget(self)
        self.empty_thumbs_widget.setAcceptDrops(True)
        self.empty_thumbs_widget.installEventFilter(self)
        l_empty = QVBoxLayout(self.empty_thumbs_widget)
        l_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l_empty.setContentsMargins(18, 28, 18, 28)
        l_empty.setSpacing(10)

        lbl_icon = QLabel()
        lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_icon.setPixmap(AuraIconFactory.icon_thumbnails().pixmap(44, 44))
        l_empty.addWidget(lbl_icon)

        self.lbl_empty_title = QLabel(LanguageManager.tr("sidebar_no_pages_title"))
        self.lbl_empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_title.setStyleSheet("color: #e2e8f0; font-size: 13px; font-weight: 600; margin-top: 4px;")
        l_empty.addWidget(self.lbl_empty_title)

        self.lbl_empty_desc = QLabel(LanguageManager.tr("sidebar_no_pages_desc"))
        self.lbl_empty_desc.setWordWrap(True)
        self.lbl_empty_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_desc.setStyleSheet("color: #94a3b8; font-size: 11px; margin-bottom: 6px; line-height: 1.4;")
        l_empty.addWidget(self.lbl_empty_desc)

        btn_style = """
            QPushButton {
                background-color: #27272a;
                color: #f4f4f5;
                border: 1px solid #3f3f46;
                border-radius: 6px;
                padding: 8px 14px;
                font-size: 12px;
                font-weight: 500;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #0284c7;
                border-color: #38bdf8;
                color: #ffffff;
            }
            QPushButton:pressed {
                background-color: #0369a1;
            }
        """

        self.btn_empty_insert_pdf = QPushButton("  " + LanguageManager.tr("sidebar_btn_add_pdf"))
        self.btn_empty_insert_pdf.setIcon(AuraIconFactory.icon_new_document())
        self.btn_empty_insert_pdf.setIconSize(QSize(18, 18))
        self.btn_empty_insert_pdf.setStyleSheet(btn_style)
        self.btn_empty_insert_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_empty_insert_pdf.clicked.connect(self._on_add_pdf_clicked)
        l_empty.addWidget(self.btn_empty_insert_pdf)

        self.btn_empty_add_blank = QPushButton("  " + LanguageManager.tr("sidebar_btn_add_blank"))
        self.btn_empty_add_blank.setIcon(AuraIconFactory.icon_add_page())
        self.btn_empty_add_blank.setIconSize(QSize(18, 18))
        self.btn_empty_add_blank.setStyleSheet(btn_style)
        self.btn_empty_add_blank.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_empty_add_blank.clicked.connect(self._on_add_blank_page_clicked)
        l_empty.addWidget(self.btn_empty_add_blank)

        l_thumbs.addWidget(self.empty_thumbs_widget)
        self.stacked.addWidget(box_thumbs)

        self.list_widget.hide()
        self.empty_thumbs_widget.show()

        # 1: Yer İmleri / İçindekiler (Bookmarks Tree)
        box_bm = QWidget()
        l_bm = QVBoxLayout(box_bm)
        l_bm.setContentsMargins(0, 0, 0, 0)
        self.tree_bookmarks = QTreeWidget()
        self.tree_bookmarks.setHeaderHidden(True)
        self.tree_bookmarks.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tree_bookmarks.setExpandsOnDoubleClick(False)
        self.tree_bookmarks.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.tree_bookmarks.itemClicked.connect(self._on_bookmark_clicked)
        self.tree_bookmarks.itemDoubleClicked.connect(self._on_bookmark_double_clicked)
        self.tree_bookmarks.itemChanged.connect(self._on_bookmark_item_changed)
        self.tree_bookmarks.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_bookmarks.customContextMenuRequested.connect(self._show_bookmark_context_menu)
        self.lbl_no_bookmarks = QLabel(LanguageManager.tr("sidebar_no_bookmarks"))
        self.lbl_no_bookmarks.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_no_bookmarks.setStyleSheet("color: #71717a; font-size: 11px; padding: 24px;")
        self.lbl_no_bookmarks.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lbl_no_bookmarks.customContextMenuRequested.connect(self._show_bookmark_context_menu)
        l_bm.addWidget(self.tree_bookmarks)
        l_bm.addWidget(self.lbl_no_bookmarks)
        self.stacked.addWidget(box_bm)

        # 2: Ekler / İliştirilmiş Dosyalar (Attachments List)
        box_att = QWidget()
        l_att = QVBoxLayout(box_att)
        l_att.setContentsMargins(0, 0, 0, 0)
        self.list_attachments = DockAttachmentsListWidget(self)
        self.list_attachments.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_attachments.customContextMenuRequested.connect(self._show_attachment_context_menu)
        self.list_attachments.itemDoubleClicked.connect(self._on_attachment_double_clicked)
        self.lbl_no_attachments = QLabel(LanguageManager.tr("sidebar_no_attachments"))
        self.lbl_no_attachments.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_no_attachments.setStyleSheet("color: #71717a; font-size: 11px; padding: 24px;")
        l_att.addWidget(self.list_attachments)
        l_att.addWidget(self.lbl_no_attachments)
        self.stacked.addWidget(box_att)

        # 3: Yorumlar & Ek Açıklamalar (Comments & Annotations)
        box_com = QWidget()
        l_com = QVBoxLayout(box_com)
        l_com.setContentsMargins(4, 4, 4, 4)
        l_com.setSpacing(4)

        self.txt_filter_comments = QLineEdit()
        self.txt_filter_comments.setPlaceholderText(LanguageManager.tr("search") + "...")
        self.txt_filter_comments.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 4px; padding: 4px 6px; color: #f1f5f9; font-size: 11px;")
        self.txt_filter_comments.textChanged.connect(self._filter_comments)
        l_com.addWidget(self.txt_filter_comments)

        self.tree_comments = QTreeWidget()
        self.tree_comments.setHeaderHidden(True)
        self.tree_comments.itemClicked.connect(self._on_comment_clicked)
        self.lbl_no_comments = QLabel(LanguageManager.tr("comments_no_items"))
        self.lbl_no_comments.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_no_comments.setStyleSheet("color: #71717a; font-size: 11px; padding: 24px;")
        l_com.addWidget(self.tree_comments)
        l_com.addWidget(self.lbl_no_comments)
        self.stacked.addWidget(box_com)

        layout.addWidget(self.stacked)
        self.setWidget(container)

    def switch_view(self, index: int):
        self.btn_tab_thumbs.setChecked(index == 0)
        self.btn_tab_bookmarks.setChecked(index == 1)
        self.btn_tab_attachments.setChecked(index == 2)
        self.btn_tab_comments.setChecked(index == 3)
        self.stacked.setCurrentIndex(index)
        if index == 0:
            self.load_thumbnails_lazy()
        elif index == 1:
            self.load_bookmarks()
        elif index == 2:
            self.load_attachments()
        elif index == 3:
            self.load_comments()

    def apply_theme(self, theme_name: str = "dark", spec: Optional[dict] = None):
        if not spec:
            return
        bg = spec.get("tb_bg", "#1c1c1e")
        main_bg = spec.get("main_bg", "#121212")
        title_bg = spec.get("tab_bg", "#242426")
        border = spec.get("tb_border", "#2d2d30")
        accent = spec.get("accent", "#38bdf8")
        text = spec.get("main_text", "#f0f0f0")
        btn_hover = spec.get("btn_hover", "#2c2c32")
        tab_text = spec.get("tab_text", "#94a3b8")

        self.setStyleSheet(f"""
            QDockWidget {{ color: {text}; background: {bg}; font-size: 12px; }}
            QDockWidget::title {{ background: {title_bg}; padding: 6px 10px; text-align: left; font-weight: 600; color: {text}; }}
            QWidget#SidebarHeader {{ background: {title_bg}; border-bottom: 1px solid {border}; }}
            QToolButton.SidebarTab {{
                background: transparent;
                color: {tab_text};
                border: none;
                border-radius: 5px;
                padding: 4px 6px;
                font-size: 11px;
                font-weight: 500;
            }}
            QToolButton.SidebarTab:hover {{
                background: {btn_hover};
                color: #ffffff;
            }}
            QToolButton.SidebarTab:checked {{
                background: {btn_hover};
                color: {accent};
                border-bottom: 2.5px solid {accent};
                font-weight: 600;
            }}
            QListWidget, QTreeWidget {{
                background-color: {main_bg};
                border: none;
                color: {text};
            }}
            QListWidget::item {{
                background-color: {title_bg};
                border: 1px solid {border};
                border-radius: 5px;
                padding: 5px;
                margin: 3px 5px;
                color: {text};
            }}
            QListWidget::item:hover {{
                background-color: {btn_hover};
                border-color: {accent};
            }}
            QListWidget::item:selected {{
                background-color: {btn_hover};
                border: 1.5px solid {accent};
                color: #ffffff;
                font-weight: bold;
            }}
            QTreeWidget::item {{
                padding: 5px 6px;
                margin: 2px 4px;
                border-radius: 4px;
                color: {text};
            }}
            QTreeWidget::item:hover {{
                background-color: {btn_hover};
                color: #ffffff;
            }}
            QTreeWidget::item:selected {{
                background-color: {btn_hover};
                color: {accent};
                font-weight: bold;
            }}
            QTreeWidget QLineEdit {{
                background-color: {main_bg};
                color: #ffffff;
                border: 1.5px solid {accent};
                border-radius: 4px;
                padding: 2px 5px;
                selection-background-color: {accent};
                selection-color: #ffffff;
                font-size: 12px;
            }}
        """)

    def _is_pos_on_bookmark_ribbon(self, pos: QPoint) -> tuple:
        item = self.list_widget.itemAt(pos)
        if not item:
            return False, None, -1
        page_idx = item.data(Qt.ItemDataRole.UserRole)
        if page_idx is None or page_idx < 0:
            return False, item, -1

        bookmarked_pages = self.get_bookmarked_pages()
        if page_idx not in bookmarked_pages:
            return False, item, page_idx

        item_rect = self.list_widget.visualItemRect(item)
        opt = QStyleOptionViewItem()
        self.list_widget.initViewItemOption(opt)
        opt.rect = item_rect
        opt.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
        opt.decorationSize = self.list_widget.iconSize()

        style = self.list_widget.style()
        icon_rect = style.subElementRect(style.SubElement.SE_ItemViewItemDecoration, opt, self.list_widget)

        ribbon_hit_rect = QRect(icon_rect.right() - 28, icon_rect.top() - 2, 30, 34)
        if ribbon_hit_rect.contains(pos):
            return True, item, page_idx
        return False, item, page_idx

    def _find_bookmark_tree_item(self, page_idx: int) -> Optional[QTreeWidgetItem]:
        def search_node(parent_item):
            for i in range(parent_item.childCount()):
                child = parent_item.child(i)
                if child.data(0, Qt.ItemDataRole.UserRole) == page_idx:
                    return child
                res = search_node(child)
                if res:
                    return res
            return None

        for i in range(self.tree_bookmarks.topLevelItemCount()):
            top_item = self.tree_bookmarks.topLevelItem(i)
            if top_item.data(0, Qt.ItemDataRole.UserRole) == page_idx:
                return top_item
            res = search_node(top_item)
            if res:
                return res
        return None

    def show_bookmark_for_page(self, page_idx: int):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            return

        # 1. Sayfaya git
        tab_doc.go_to_page(page_idx)

        # 2. İçindekiler sekmesine geç
        self.switch_view(1)

        # 3. İlgili yer imi öğesini ağaçta bul ve seç
        target_item = self._find_bookmark_tree_item(page_idx)
        if target_item:
            curr = target_item.parent()
            while curr:
                curr.setExpanded(True)
                curr = curr.parent()

            self.tree_bookmarks.clearSelection()
            target_item.setSelected(True)
            self.tree_bookmarks.setCurrentItem(target_item)
            self.tree_bookmarks.scrollToItem(target_item, QAbstractItemView.ScrollHint.PositionAtCenter)
            self.tree_bookmarks.setFocus()

            title = target_item.text(0)
            if hasattr(self.main_window, 'statusBar') and self.main_window.statusBar():
                self.main_window.statusBar().showMessage(LanguageManager.tr("ui_yer_imi_sayfa", title=title, value=page_idx + 1), 3500)
        else:
            if hasattr(self.main_window, 'statusBar') and self.main_window.statusBar():
                self.main_window.statusBar().showMessage(LanguageManager.tr("ui_sayfa_yer_imi_gosterildi", value=page_idx + 1), 3000)

    def eventFilter(self, source, event):
        if source == self.list_widget.viewport():
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                is_hit, item, page_idx = self._is_pos_on_bookmark_ribbon(event.pos())
                if is_hit and page_idx >= 0:
                    self.show_bookmark_for_page(page_idx)
                    return True
            elif event.type() == QEvent.Type.MouseMove:
                is_hit, item, page_idx = self._is_pos_on_bookmark_ribbon(event.pos())
                if is_hit:
                    self.list_widget.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    self.list_widget.viewport().unsetCursor()
            elif event.type() == QEvent.Type.Leave:
                self.list_widget.viewport().unsetCursor()

        if source in (self.list_widget, getattr(self, 'empty_thumbs_widget', None)):
            if event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
                if event.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith('.pdf') for u in event.mimeData().urls()):
                    event.acceptProposedAction()
                    return True
            elif event.type() == QEvent.Type.Drop:
                if event.mimeData().hasUrls():
                    pdf_urls = [u for u in event.mimeData().urls() if u.toLocalFile().lower().endswith('.pdf')]
                    if pdf_urls:
                        self.main_window.handle_dropped_urls(pdf_urls)
                        event.acceptProposedAction()
                        return True
        return super().eventFilter(source, event)

    def _show_thumbnails_context_menu(self, pos, source_widget=None):
        if source_widget is None:
            source_widget = self.sender()
        if source_widget == getattr(self, 'empty_thumbs_widget', None):
            global_pos = self.empty_thumbs_widget.mapToGlobal(pos)
            item = None
        else:
            global_pos = self.list_widget.mapToGlobal(pos)
            item = self.list_widget.itemAt(pos)

        idx = item.data(Qt.ItemDataRole.UserRole) if item else -1
        tab_doc = self.main_window.get_current_tab_doc()

        menu = QMenu(self)
        apply_dialog_theme(menu, self)
        
        act_show_bm = None
        if item and idx >= 0 and idx in self.get_bookmarked_pages():
            act_show_bm = menu.addAction(AuraIconFactory.icon_bookmark(), LanguageManager.tr("sidebar_show_in_toc"))
            menu.addSeparator()

        act_add_blank = menu.addAction(AuraIconFactory.icon_add_page(), LanguageManager.tr("sidebar_btn_add_blank"))
        act_change_style = menu.addAction(AuraIconFactory.icon_brush(), LanguageManager.tr("change_page_style_action")) if item else None
        act_insert_pdf = menu.addAction(AuraIconFactory.icon_new_document(), LanguageManager.tr("sidebar_btn_add_pdf"))
        act_del = menu.addAction(AuraIconFactory.icon_trash(), LanguageManager.tr("sidebar_delete_page")) if item else None
        
        chosen = menu.exec(global_pos)
        if not chosen:
            return

        if chosen == act_show_bm:
            self.show_bookmark_for_page(idx)
        elif chosen == act_add_blank:
            self._on_add_blank_page_clicked(idx if idx >= 0 else None)
        elif chosen == act_change_style and item and hasattr(self.main_window, 'show_change_page_style_dialog'):
            self.main_window.show_change_page_style_dialog(idx)
        elif chosen == act_insert_pdf:
            if tab_doc and tab_doc.doc is not None:
                path, _ = QFileDialog.getOpenFileName(
                    self,
                    LanguageManager.tr("sidebar_select_pdf"),
                    "",
                    LanguageManager.tr("sidebar_pdf_filter")
                )
                if path:
                    try:
                        tab_doc.insert_pdf_at(path, idx if idx >= 0 else None)
                    except Exception as e:
                        QMessageBox.warning(self, LanguageManager.tr("app_title"), str(e))
            else:
                self._on_add_pdf_clicked()
        elif chosen == act_del and item:
            if tab_doc and tab_doc.doc is not None:
                tab_doc.delete_page(idx)

    def _on_add_blank_page_clicked(self, after_page: Optional[int] = None):
        tab_doc = self.main_window.get_current_tab_doc() if self.main_window else None
        if after_page is None and tab_doc and hasattr(self, 'list_widget') and self.list_widget.count() > 0:
            curr_item = self.list_widget.currentItem()
            if curr_item:
                val = curr_item.data(Qt.ItemDataRole.UserRole)
                if isinstance(val, int) and 0 <= val < len(tab_doc.doc):
                    after_page = val
        if after_page is not None and tab_doc:
            tab_doc.current_page_idx = after_page
        if hasattr(self.main_window, 'show_new_page_dialog'):
            self.main_window.show_new_page_dialog()
            return

        curr_item = self.list_widget.currentItem() if (tab_doc and tab_doc.doc is not None) else None
        idx = after_page if after_page is not None else (curr_item.data(Qt.ItemDataRole.UserRole) if curr_item else None)

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #242426; color: #f1f5f9; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 8px 24px; border-radius: 4px; font-size: 13px; }
            QMenu::item:selected { background-color: #0284c7; color: #ffffff; }
        """)

        styles = [
            (LanguageManager.tr("template_blank"), "blank"),
            (LanguageManager.tr("template_grid"), "grid"),
            (LanguageManager.tr("template_lines"), "lined"),
            (LanguageManager.tr("template_dotted"), "dotted"),
            (LanguageManager.tr("template_cornell"), "cornell"),
            (LanguageManager.tr("template_cover"), "cover")
        ]

        for name, style_code in styles:
            action = menu.addAction(name)
            action.setData(style_code)

        if not tab_doc or tab_doc.doc is None:
            pos = self.btn_empty_add_blank.mapToGlobal(QPoint(0, self.btn_empty_add_blank.height())) if hasattr(self, 'btn_empty_add_blank') else QCursor.pos()
        else:
            pos = QCursor.pos()

        chosen = menu.exec(pos)
        if chosen:
            style = chosen.data()
            if tab_doc and tab_doc.doc is not None:
                tab_doc.insert_blank_page(idx, style=style)
            else:
                self.main_window.new_blank_document(style)

    def _on_add_pdf_clicked(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if tab_doc and tab_doc.doc is not None:
            curr_item = self.list_widget.currentItem()
            idx = curr_item.data(Qt.ItemDataRole.UserRole) if curr_item else None
            if idx is None:
                idx = getattr(tab_doc, 'current_page_idx', None)
            path, _ = QFileDialog.getOpenFileName(
                self,
                LanguageManager.tr("sidebar_select_pdf"),
                "",
                LanguageManager.tr("sidebar_pdf_filter")
            )
            if path:
                try:
                    tab_doc.insert_pdf_at(path, idx)
                except Exception as e:
                    QMessageBox.warning(self, LanguageManager.tr("app_title"), str(e))
        else:
            paths, _ = QFileDialog.getOpenFileNames(
                self,
                LanguageManager.tr("sidebar_select_pdf"),
                "",
                LanguageManager.tr("sidebar_pdf_filter")
            )
            if paths:
                for path in paths:
                    self.main_window.add_pdf_tab(path)

    def _on_pages_reordered(self, parent, start, end, destination, row):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc: return
        new_order = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            new_order.append(item.data(Qt.ItemDataRole.UserRole))
        tab_doc.reorder_pages(new_order)
        
        for i in range(self.list_widget.count()):
            self.list_widget.item(i).setData(Qt.ItemDataRole.UserRole, i)
        
        self.load_thumbnails_lazy()

    def _on_item_clicked(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        tab_doc = self.main_window.get_current_tab_doc()
        if idx is not None and tab_doc:
            tab_doc.go_to_page(idx)

    def _on_bookmark_clicked(self, item, column):
        page_idx = item.data(0, Qt.ItemDataRole.UserRole)
        tab_doc = self.main_window.get_current_tab_doc()
        if page_idx is not None and tab_doc:
            tab_doc.go_to_page(page_idx)

    def _on_bookmark_double_clicked(self, item, column):
        if not item:
            return
        self.tree_bookmarks.editItem(item, 0)

    def _on_bookmark_item_changed(self, item, column):
        if getattr(self, '_loading_bookmarks', False):
            return
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            return

        new_title = item.text(0).strip()
        old_title = item.data(0, Qt.ItemDataRole.UserRole + 2)
        toc_idx = item.data(0, Qt.ItemDataRole.UserRole + 1)
        page_idx = item.data(0, Qt.ItemDataRole.UserRole)

        if not new_title:
            # Boş başlığa izin verilmez, eski başlığa geri dön
            self._loading_bookmarks = True
            item.setText(0, old_title or "")
            self._loading_bookmarks = False
            return

        if new_title == old_title:
            return

        try:
            toc = tab_doc.doc.get_toc(simple=False)
            old_toc = [list(e) for e in toc]
            found = False

            # Önce kesin TOC indeksine göre kontrol et
            if toc_idx is not None and 0 <= toc_idx < len(toc):
                if toc[toc_idx][1] == old_title:
                    toc[toc_idx][1] = new_title
                    found = True

            # Bulunamazsa eski başlık ve sayfa numarasına göre ara
            if not found:
                target_page_1_based = (page_idx + 1) if page_idx is not None else None
                for i, entry in enumerate(toc):
                    if entry[1] == old_title and (target_page_1_based is None or (len(entry) > 2 and entry[2] == target_page_1_based)):
                        toc[i][1] = new_title
                        found = True
                        break

            # Sadece başlığa göre ara
            if not found:
                for i, entry in enumerate(toc):
                    if entry[1] == old_title:
                        toc[i][1] = new_title
                        found = True
                        break

            if found:
                tab_doc.doc.set_toc(toc)
                tab_doc.set_modified(True)
                tab_doc.push_undo_action({
                    "type": "bookmark",
                    "old_toc": old_toc,
                    "new_toc": [list(e) for e in toc]
                })
                item.setData(0, Qt.ItemDataRole.UserRole + 2, new_title)
                if hasattr(tab_doc, 'update_bookmark_ribbons'):
                    tab_doc.update_bookmark_ribbons()
                if hasattr(self, 'refresh_bookmark_indicators'):
                    self.refresh_bookmark_indicators()
                if hasattr(self.main_window, 'statusBar') and self.main_window.statusBar():
                    self.main_window.statusBar().showMessage(LanguageManager.tr("ui_yer_imi_guncellendi", new_title=new_title), 3000)
        except Exception as e:
            print(f"Yer imi yeniden adlandırma hatası: {e}")

    def load_bookmarks(self):
        self._loading_bookmarks = True
        self.tree_bookmarks.blockSignals(True)
        self.tree_bookmarks.clear()
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            self.tree_bookmarks.hide()
            self.lbl_no_bookmarks.show()
            self.tree_bookmarks.blockSignals(False)
            self._loading_bookmarks = False
            if hasattr(self, 'refresh_bookmark_indicators'):
                self.refresh_bookmark_indicators()
            return
        
        try:
            toc = tab_doc.doc.get_toc(simple=False)
        except Exception:
            toc = []

        if not toc:
            self.tree_bookmarks.hide()
            self.lbl_no_bookmarks.show()
            self.tree_bookmarks.blockSignals(False)
            self._loading_bookmarks = False
            if tab_doc and hasattr(tab_doc, 'update_bookmark_ribbons'):
                tab_doc.update_bookmark_ribbons()
            if hasattr(self, 'refresh_bookmark_indicators'):
                self.refresh_bookmark_indicators()
            return

        self.lbl_no_bookmarks.hide()
        self.tree_bookmarks.show()

        items_by_level = {0: self.tree_bookmarks.invisibleRootItem()}
        first_item_for_page = {}

        for toc_idx, entry in enumerate(toc):
            lvl = entry[0]
            title = str(entry[1] or "").strip()
            page_1_based = entry[2] if len(entry) > 2 and isinstance(entry[2], int) else 0

            is_sub = False
            # Eğer bu sayfaya ait daha önce eklenmiş bir ana yer imi varsa, bunu onun altına alt başlık yap
            if page_1_based > 0 and page_1_based in first_item_for_page:
                parent = first_item_for_page[page_1_based]
                is_sub = True
            else:
                parent = items_by_level.get(lvl - 1, self.tree_bookmarks.invisibleRootItem())

            tree_item = QTreeWidgetItem(parent)
            tree_item.setFlags(tree_item.flags() | Qt.ItemFlag.ItemIsEditable)
            tree_item.setText(0, f"{title}")
            tree_item.setIcon(0, AuraIconFactory.icon_bookmark())

            if page_1_based > 0:
                if is_sub:
                    tree_item.setToolTip(0, LanguageManager.tr("ui_sayfa_alt_yer_imi_cift_tiklayarak", page_1_based=page_1_based))
                    tree_item.setForeground(0, QBrush(QColor("#94a3b8")))
                else:
                    tree_item.setToolTip(0, LanguageManager.tr("ui_sayfa_cift_tiklayarak_yeniden_adlandirin_f2", page_1_based=page_1_based))
                    tree_item.setForeground(0, QBrush(QColor("#f1f5f9")))
                tree_item.setData(0, Qt.ItemDataRole.UserRole, page_1_based - 1)
            else:
                tree_item.setToolTip(0, LanguageManager.tr("ui_cift_tiklayarak_yeniden_adlandirin_f2"))
                tree_item.setData(0, Qt.ItemDataRole.UserRole, None)

            tree_item.setData(0, Qt.ItemDataRole.UserRole + 1, toc_idx)
            tree_item.setData(0, Qt.ItemDataRole.UserRole + 2, title)
            tree_item.setData(0, Qt.ItemDataRole.UserRole + 3, lvl)
            tree_item.setData(0, Qt.ItemDataRole.UserRole + 4, is_sub)

            if page_1_based > 0 and page_1_based not in first_item_for_page:
                first_item_for_page[page_1_based] = tree_item

            if not is_sub:
                items_by_level[lvl] = tree_item

        self.tree_bookmarks.expandAll()
        self.tree_bookmarks.blockSignals(False)
        self._loading_bookmarks = False

        if tab_doc and hasattr(tab_doc, 'update_bookmark_ribbons'):
            tab_doc.update_bookmark_ribbons()
        if hasattr(self, 'refresh_bookmark_indicators'):
            self.refresh_bookmark_indicators()

    def load_attachments(self):
        self.list_attachments.clear()
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            self.list_attachments.hide()
            self.lbl_no_attachments.show()
            return

        try:
            names = tab_doc.doc.embfile_names() if hasattr(tab_doc.doc, 'embfile_names') else []
        except Exception:
            names = []

        if not names:
            self.list_attachments.hide()
            self.lbl_no_attachments.show()
            return

        self.lbl_no_attachments.hide()
        self.list_attachments.show()

        for name in names:
            info = {}
            try:
                info = tab_doc.doc.embfile_info(name)
            except Exception:
                pass
            size_bytes = info.get("size", 0) if isinstance(info, dict) else 0
            if size_bytes > 1024 * 1024:
                size_str = f"{size_bytes / (1024*1024):.1f} MB"
            elif size_bytes > 1024:
                size_str = f"{size_bytes / 1024:.1f} KB"
            elif size_bytes > 0:
                size_str = f"{size_bytes} B"
            else:
                size_str = ""

            display_text = f"{name}"
            if size_str:
                display_text += f" ({size_str})"
            item = QListWidgetItem(AuraIconFactory.icon_attachment(), display_text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.list_attachments.addItem(item)

    def load_comments(self):
        self.tree_comments.clear()
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            self.tree_comments.hide()
            self.lbl_no_comments.show()
            return

        items_found = 0
        pages_dict = {}

        # 1. Dokümandaki PyMuPDF ek açıklamaları
        for p_idx in range(len(tab_doc.doc)):
            try:
                page = tab_doc.doc[p_idx]
                for annot in page.annots():
                    a_type_name = annot.type[1]
                    info = annot.info or {}
                    content = info.get("content", "") or annot.get_text() or a_type_name
                    pages_dict.setdefault(p_idx, []).append({
                        "type": a_type_name,
                        "title": content[:60],
                        "rect": annot.rect,
                        "page": p_idx
                    })
                    items_found += 1
            except Exception:
                pass

        # 2. Sahnede çizilmiş serbest yorum nesneleri (Metin kutuları yorum DEĞİLDİR)
        for d in getattr(tab_doc, 'drawings', []):
            if d.get("type") == "comment" and d.get("text"):
                p_idx = d.get("page", 0)
                text_preview = d.get("text", "")
                pages_dict.setdefault(p_idx, []).append({
                    "type": "comment",
                    "title": str(text_preview)[:60],
                    "rect": None,
                    "y": d.get("y", 0),
                    "page": p_idx
                })
                items_found += 1

        if items_found == 0:
            self.tree_comments.hide()
            self.lbl_no_comments.show()
            return

        self.lbl_no_comments.hide()
        self.tree_comments.show()

        for p_idx in sorted(pages_dict.keys()):
            annots = pages_dict[p_idx]
            page_item = QTreeWidgetItem(self.tree_comments)
            page_item.setText(0, LanguageManager.tr("ui_sayfa", value=p_idx + 1, len_annots=len(annots)))
            page_item.setExpanded(True)
            for a in annots:
                sub = QTreeWidgetItem(page_item)
                icon = AuraIconFactory.icon_highlighter() if "high" in a['type'].lower() else AuraIconFactory.icon_comments()
                sub.setIcon(0, icon)
                sub.setText(0, f"[{a['type']}] {a['title']}")
                sub.setData(0, Qt.ItemDataRole.UserRole, a)

    def _on_comment_clicked(self, item, column):
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data or not isinstance(data, dict):
            return
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc:
            return
        p_idx = data.get("page", 0)
        tab_doc.go_to_page(p_idx)

    def _filter_comments(self, text: str):
        query = text.strip().lower()
        for i in range(self.tree_comments.topLevelItemCount()):
            top = self.tree_comments.topLevelItem(i)
            match_any = False
            for j in range(top.childCount()):
                child = top.child(j)
                txt = child.text(0).lower()
                visible = not query or query in txt
                child.setHidden(not visible)
                if visible:
                    match_any = True
            top.setHidden(not match_any)

    def _show_bookmark_context_menu(self, pos):
        item = self.tree_bookmarks.itemAt(pos)
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #242426; color: #f1f5f9; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 6px 18px; border-radius: 4px; font-size: 12px; }
            QMenu::item:selected { background-color: #0284c7; color: #ffffff; }
        """)
        
        act_rename = menu.addAction(AuraIconFactory.icon_bookmark(), LanguageManager.tr("ui_yeniden_adlandir_f2")) if item else None
        act_add_sub = menu.addAction(AuraIconFactory.icon_bookmark(), LanguageManager.tr("bookmark_ribbon_add_sub")) if item else None
        act_edit = menu.addAction(LanguageManager.tr("ui_duzenle_baslik_sayfa")) if item else None
        act_add = menu.addAction(LanguageManager.tr("ui_yeni_yer_imi_ekle"))
        act_del = menu.addAction(LanguageManager.tr("sticky_delete")) if item else None
        
        chosen = menu.exec(self.tree_bookmarks.mapToGlobal(pos))
        if chosen == act_rename and item:
            self.tree_bookmarks.editItem(item, 0)
        elif chosen == act_add_sub and item:
            self._add_sub_bookmark(item)
        elif chosen == act_add:
            self._add_bookmark(item)
        elif chosen == act_edit and item:
            self._edit_bookmark(item)
        elif chosen == act_del and item:
            self._delete_bookmark(item)

    def _add_sub_bookmark(self, parent_item):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc or not parent_item: return
        page_idx = parent_item.data(0, Qt.ItemDataRole.UserRole)
        if page_idx is not None:
            tab_doc.add_custom_page_bookmark(page_idx)
        else:
            self._add_bookmark(parent_item)

    def _add_bookmark(self, parent_item=None):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc: return

        curr_page = getattr(tab_doc, 'current_page', 0) + 1
        from src.ui.dialogs.media_dialogs import AuraAddBookmarkDialog
        dlg = AuraAddBookmarkDialog(self, default_page=curr_page, show_page=True)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        title = dlg.bookmark_name()
        page_num = dlg.bookmark_page()
        if not title or page_num is None:
            return
        
        toc = tab_doc.doc.get_toc(simple=False)
        old_toc = [list(e) for e in toc]

        # Bu sayfaya ait mevcut yer imleri var mı kontrol et
        existing_indices = [
            i for i, entry in enumerate(toc)
            if len(entry) > 2 and isinstance(entry[2], int) and entry[2] == page_num
        ]
        
        if parent_item:
            insert_idx = len(toc)
            level = 1
            for i, entry in enumerate(toc):
                if entry[1] == parent_item.text(0):
                    insert_idx = i + 1
                    level = entry[0] + 1
                    break
        elif existing_indices:
            parent_level = toc[existing_indices[0]][0]
            level = parent_level + 1
            insert_idx = existing_indices[-1] + 1
        else:
            level = 1
            insert_idx = len(toc)
            for i, entry in enumerate(toc):
                p_num = entry[2] if len(entry) > 2 and isinstance(entry[2], int) else 0
                if p_num > page_num:
                    insert_idx = i
                    break
        
        toc.insert(insert_idx, [level, title, page_num])
        tab_doc.doc.set_toc(toc)
        tab_doc.set_modified(True)
        tab_doc.push_undo_action({
            "type": "bookmark",
            "old_toc": old_toc,
            "new_toc": [list(e) for e in toc]
        })
        self.load_bookmarks()

    def _edit_bookmark(self, item):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc: return
        
        old_title = item.text(0)
        old_page = item.data(0, Qt.ItemDataRole.UserRole)
        default_page = (old_page + 1) if old_page is not None else 1
        from src.ui.dialogs.media_dialogs import AuraAddBookmarkDialog as _AuraBMDlg
        dlg = _AuraBMDlg(
            self, default_name=old_title, default_page=default_page, show_page=True,
            title=LanguageManager.tr("ui_yer_imini_duzenle"),
            label=LanguageManager.tr("ui_yeni_baslik"),
        )
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        title = dlg.bookmark_name()
        if not title:
            return
        new_page_val = dlg.bookmark_page()
        if new_page_val is None:
            return
        new_page = new_page_val
        
        toc = tab_doc.doc.get_toc(simple=False)
        old_toc = [list(e) for e in toc]
        toc_idx = item.data(0, Qt.ItemDataRole.UserRole + 1)

        found_idx = -1
        if toc_idx is not None and 0 <= toc_idx < len(toc) and toc[toc_idx][1] == old_title:
            found_idx = toc_idx
        else:
            for i, entry in enumerate(toc):
                if entry[1] == old_title:
                    found_idx = i
                    break

        if found_idx >= 0:
            toc[found_idx][1] = title
            if len(toc[found_idx]) > 2:
                toc[found_idx][2] = new_page
            else:
                toc[found_idx].append(new_page)

        tab_doc.doc.set_toc(toc)
        tab_doc.set_modified(True)
        tab_doc.push_undo_action({
            "type": "bookmark",
            "old_toc": old_toc,
            "new_toc": [list(e) for e in toc]
        })
        self.load_bookmarks()

    def _delete_bookmark(self, item):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc: return
        
        toc = tab_doc.doc.get_toc(simple=False)
        old_toc = [list(e) for e in toc]
        old_title = item.text(0)
        toc_idx = item.data(0, Qt.ItemDataRole.UserRole + 1)
        
        remove_indices = []
        found_idx = -1

        if toc_idx is not None and 0 <= toc_idx < len(toc) and toc[toc_idx][1] == old_title:
            found_idx = toc_idx
        else:
            for i, entry in enumerate(toc):
                if entry[1] == old_title:
                    found_idx = i
                    break

        if found_idx >= 0:
            found_level = toc[found_idx][0]
            remove_indices.append(found_idx)
            for i in range(found_idx + 1, len(toc)):
                if toc[i][0] > found_level:
                    remove_indices.append(i)
                else:
                    break

            for i in reversed(remove_indices):
                del toc[i]
                
            tab_doc.doc.set_toc(toc)
            tab_doc.set_modified(True)
            tab_doc.push_undo_action({
                "type": "bookmark",
                "old_toc": old_toc,
                "new_toc": [list(e) for e in toc]
            })
            self.load_bookmarks()

    def _delete_selected_attachments(self):
        items = self.list_attachments.selectedItems()
        if not items:
            cur = self.list_attachments.currentItem()
            if cur:
                items = [cur]
        if not items:
            return
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            return
        changed = False
        for it in items:
            name = it.data(Qt.ItemDataRole.UserRole)
            if name:
                try:
                    tab_doc.doc.embfile_del(name)
                    changed = True
                except Exception:
                    pass
        if changed:
            tab_doc.set_modified(True)
            self.load_attachments()
            if hasattr(self.main_window, 'aura_right_sidebar') and self.main_window.aura_right_sidebar:
                self.main_window.aura_right_sidebar.load_attachments()

    def _show_attachment_context_menu(self, pos):
        item = self.list_attachments.itemAt(pos)
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #242426; color: #f1f5f9; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 4px; }
            QMenu::item { padding: 6px 18px; border-radius: 4px; font-size: 12px; }
            QMenu::item:selected { background-color: #0284c7; color: #ffffff; }
        """)
        
        act_add = menu.addAction(AuraIconFactory.icon_plus("#38bdf8"), LanguageManager.tr("sidebar_add_attachment"))
        act_open = menu.addAction(AuraIconFactory.icon_open_file("#38bdf8"), LanguageManager.tr("sidebar_open_attachment")) if item else None
        act_save = menu.addAction(AuraIconFactory.icon_save("#38bdf8"), LanguageManager.tr("sidebar_save_attachment")) if item else None
        act_del = menu.addAction(AuraIconFactory.icon_trash("#ef4444"), LanguageManager.tr("sidebar_delete_attachment")) if item else None
        
        chosen = menu.exec(self.list_attachments.mapToGlobal(pos))
        if chosen == act_add:
            self._add_attachment()
        elif item:
            name = item.data(Qt.ItemDataRole.UserRole)
            if chosen == act_open:
                self._open_attachment(name)
            elif chosen == act_save:
                self._save_attachment(name)
            elif chosen == act_del:
                self._delete_selected_attachments()

    def _add_attachment(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc: return
        path, _ = QFileDialog.getOpenFileName(self, LanguageManager.tr("sidebar_add_attachment"))
        if path:
            try:
                with open(path, "rb") as f:
                    content = f.read()
                basename = os.path.basename(path)
                tab_doc.doc.embfile_add(basename, content)
                tab_doc.set_modified(True)
                self.load_attachments()
                if hasattr(self.main_window, 'aura_right_sidebar') and self.main_window.aura_right_sidebar:
                    self.main_window.aura_right_sidebar.load_attachments()
            except Exception as e:
                QMessageBox.warning(self, LanguageManager.tr("error"), f"{e}")

    def _delete_attachment(self, name):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc: return
        try:
            tab_doc.doc.embfile_del(name)
            tab_doc.set_modified(True)
            self.load_attachments()
            if hasattr(self.main_window, 'aura_right_sidebar') and self.main_window.aura_right_sidebar:
                self.main_window.aura_right_sidebar.load_attachments()
        except Exception as e:
            QMessageBox.warning(self, LanguageManager.tr("error"), f"{e}")

    def _on_attachment_double_clicked(self, item):
        name = item.data(Qt.ItemDataRole.UserRole)
        if name:
            self._open_attachment(name)

    def _open_attachment(self, name: str):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            return
        try:
            content = tab_doc.doc.embfile_get(name)
            temp_dir = tempfile.gettempdir()
            safe_name = ntpath.basename(name.replace('/', '\\')) or 'attachment'
            out_path = os.path.join(temp_dir, safe_name)
            with open(out_path, "wb") as f:
                f.write(content)
            if not open_path(out_path):
                raise OSError(out_path)
        except Exception as e:
            QMessageBox.warning(self, LanguageManager.tr("app_title"), LanguageManager.tr("ui_ek_acilamadi", e=e))

    def _save_attachment(self, name: str):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            return
        try:
            content = tab_doc.doc.embfile_get(name)
            safe_name = ntpath.basename(name.replace('/', '\\')) or 'attachment'
            out_path, _ = QFileDialog.getSaveFileName(self, LanguageManager.tr("sidebar_save_attachment"), safe_name)
            if out_path:
                with open(out_path, "wb") as f:
                    f.write(content)
                QMessageBox.information(self, LanguageManager.tr("app_title"), LanguageManager.tr("sidebar_attachment_saved", path=out_path))
        except Exception as e:
            QMessageBox.warning(self, LanguageManager.tr("app_title"), f"Ek kaydedilemedi:\n{e}")

    def retranslate_ui(self):
        self.setWindowTitle(LanguageManager.tr("dock_title"))
        self.btn_tab_thumbs.setText(" " + LanguageManager.tr("sidebar_thumbnails"))
        self.btn_tab_bookmarks.setText(" " + LanguageManager.tr("sidebar_bookmarks"))
        self.btn_tab_attachments.setText(" " + LanguageManager.tr("sidebar_attachments"))
        self.lbl_no_bookmarks.setText(LanguageManager.tr("sidebar_no_bookmarks"))
        self.lbl_no_attachments.setText(LanguageManager.tr("sidebar_no_attachments"))
        if hasattr(self, 'lbl_empty_title'):
            self.lbl_empty_title.setText(LanguageManager.tr("sidebar_no_pages_title"))
        if hasattr(self, 'lbl_empty_desc'):
            self.lbl_empty_desc.setText(LanguageManager.tr("sidebar_no_pages_desc"))
        if hasattr(self, 'btn_empty_insert_pdf'):
            self.btn_empty_insert_pdf.setText("  " + LanguageManager.tr("sidebar_btn_add_pdf"))
        if hasattr(self, 'btn_empty_add_blank'):
            self.btn_empty_add_blank.setText("  " + LanguageManager.tr("sidebar_btn_add_blank"))

    def get_bookmarked_pages(self, force_refresh: bool = False) -> set:
        if not force_refresh and self._bookmarked_pages_cache is not None:
            return self._bookmarked_pages_cache
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not tab_doc.doc:
            return set()
        try:
            toc = tab_doc.doc.get_toc(simple=False)
            self._bookmarked_pages_cache = {
                entry[2] - 1 for entry in toc
                if len(entry) > 2 and isinstance(entry[2], int) and entry[2] >= 1
            }
            return self._bookmarked_pages_cache
        except Exception:
            self._bookmarked_pages_cache = set()
            return self._bookmarked_pages_cache

    def _draw_bookmark_ribbon_badge(self, base_pixmap: QPixmap) -> QPixmap:
        pix = base_pixmap.copy()
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rw = 16.0
        rh = 24.0
        rnotch = 5.5
        rx = max(0.0, float(pix.width()) - rw - 5.0)
        ry = 0.0

        # 1. Gölge efekti
        shadow_path = QPainterPath()
        shadow_path.moveTo(rx + 1.0, ry + 1.0)
        shadow_path.lineTo(rx + rw + 1.0, ry + 1.0)
        shadow_path.lineTo(rx + rw + 1.0, ry + rh + 1.5)
        shadow_path.lineTo(rx + rw / 2.0 + 1.0, ry + rh - rnotch + 1.5)
        shadow_path.lineTo(rx + 1.0, ry + rh + 1.5)
        shadow_path.closeSubpath()
        painter.fillPath(shadow_path, QColor(0, 0, 0, 80))

        # 2. Kurdele gövdesi (Kırmızı-koral gradient)
        ribbon_path = QPainterPath()
        ribbon_path.moveTo(rx, ry)
        ribbon_path.lineTo(rx + rw, ry)
        ribbon_path.lineTo(rx + rw, ry + rh)
        ribbon_path.lineTo(rx + rw / 2.0, ry + rh - rnotch)
        ribbon_path.lineTo(rx, ry + rh)
        ribbon_path.closeSubpath()

        grad = QLinearGradient(rx, ry, rx + rw, ry + rh)
        grad.setColorAt(0.0, QColor("#fb7185"))
        grad.setColorAt(0.45, QColor("#ef4444"))
        grad.setColorAt(1.0, QColor("#be123c"))

        painter.setPen(QPen(QColor("#881337"), 1.0))
        painter.setBrush(QBrush(grad))
        painter.drawPath(ribbon_path)

        # 3. Üst kenar katlantı yansıması
        painter.setPen(QPen(QColor(255, 255, 255, 160), 1.0))
        painter.drawLine(QPointF(rx + 1, ry + 0.5), QPointF(rx + rw - 1, ry + 0.5))

        # 4. Minyatür iç beyaz yer imi ikonu
        iw = 6.6
        ih = 8.8
        inot = 2.2
        ix = rx + (rw - iw) / 2.0
        iy = ry + 4.0
        ipath = QPainterPath()
        ipath.moveTo(ix, iy)
        ipath.lineTo(ix + iw, iy)
        ipath.lineTo(ix + iw, iy + ih)
        ipath.lineTo(ix + iw / 2.0, iy + ih - inot)
        ipath.lineTo(ix, iy + ih)
        ipath.closeSubpath()

        painter.setPen(QPen(QColor(255, 255, 255, 235), 0.9))
        painter.setBrush(QBrush(QColor(255, 255, 255, 75)))
        painter.drawPath(ipath)

        painter.end()
        return pix

    def _create_placeholder_pixmap(self, is_bookmarked: bool = False) -> QPixmap:
        pix = QPixmap(100, 140)
        pix.fill(QColor(36, 36, 36))
        if is_bookmarked:
            return self._draw_bookmark_ribbon_badge(pix)
        return pix

    def refresh_bookmark_indicators(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not self.is_loaded:
            return
        self._bookmarked_pages_cache = None
        bookmarked_pages = self.get_bookmarked_pages(force_refresh=True)
        for idx in range(self.list_widget.count()):
            item = self.list_widget.item(idx)
            if not item:
                continue
            is_bm = idx in bookmarked_pages
            if idx in self._raw_thumb_images:
                base_img = self._raw_thumb_images[idx]
                pix = QPixmap.fromImage(base_img)
                if is_bm:
                    pix = self._draw_bookmark_ribbon_badge(pix)
                item.setIcon(QIcon(pix))
            else:
                pix = self._create_placeholder_pixmap(is_bm)
                item.setIcon(QIcon(pix))

            p_num = idx + 1
            if is_bm:
                item.setToolTip(LanguageManager.tr("ui_sayfa_yer_imi_ekli", p_num=p_num))
            else:
                item.setToolTip(LanguageManager.tr("ui_sayfa_2", p_num=p_num))

    def load_thumbnails_lazy(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or tab_doc.doc is None or len(tab_doc.doc) == 0:
            self.list_widget.clear()
            self.list_widget.hide()
            if hasattr(self, 'empty_thumbs_widget'):
                self.empty_thumbs_widget.show()
            self.is_loaded = False
            self._current_tab_doc = None
            self._rendered_pages.clear()
            self._render_queue.clear()
            self._raw_thumb_images.clear()
            self._bookmarked_pages_cache = None
            self.tree_bookmarks.clear()
            self.tree_bookmarks.hide()
            self.lbl_no_bookmarks.show()
            self.list_attachments.clear()
            self.list_attachments.hide()
            self.lbl_no_attachments.show()
            return

        if hasattr(self, 'empty_thumbs_widget'):
            self.empty_thumbs_widget.hide()
        self.list_widget.show()

        total_pages = len(tab_doc.doc)
        curr_idx = getattr(tab_doc, 'current_page_idx', 0)

        # Fast path: already loaded for this tab_doc with same page count
        if self.is_loaded and self._current_tab_doc == tab_doc and self.list_widget.count() == total_pages:
            self.update_thumbnail(curr_idx)
            self.select_page(curr_idx)
            return

        # New document or cache invalidation
        self._render_timer.stop()
        self.list_widget.clear()
        self._rendered_pages.clear()
        self._render_queue.clear()
        self._raw_thumb_images.clear()
        self._bookmarked_pages_cache = None
        self._current_tab_doc = tab_doc
        self.load_bookmarks()
        self.load_attachments()

        # Create lightweight placeholder items instantly (<1ms)
        bookmarked_pages = self.get_bookmarked_pages()
        for idx in range(total_pages):
            is_bm = idx in bookmarked_pages
            placeholder_pix = self._create_placeholder_pixmap(is_bm)
            lbl = f"{idx + 1}"
            try:
                if hasattr(tab_doc.doc[idx], 'get_label'):
                    pl = tab_doc.doc[idx].get_label()
                    if pl and pl != str(idx + 1):
                        lbl = f"{idx + 1} ({pl})"
            except Exception:
                pass
            item = QListWidgetItem(QIcon(placeholder_pix), lbl)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item.setData(Qt.ItemDataRole.UserRole, idx)
            if is_bm:
                item.setToolTip(LanguageManager.tr("ui_sayfa_yer_imi_ekli_2", value=idx + 1))
            else:
                item.setToolTip(LanguageManager.tr("ui_sayfa_3", value=idx + 1))
            self.list_widget.addItem(item)
        self.is_loaded = True

        # Render current viewed page and immediate neighbors first
        immediate_pages = [curr_idx]
        for offset in (1, -1, 2, -2):
            p = curr_idx + offset
            if 0 <= p < total_pages:
                immediate_pages.append(p)

        for p in immediate_pages:
            self.update_thumbnail(p)

        # Immediately select and center on current page!
        self.select_page(curr_idx)

        # Queue remaining pages ordered by distance from current page
        remaining = [p for p in range(total_pages) if p not in self._rendered_pages]
        remaining.sort(key=lambda p: abs(p - curr_idx))
        self._render_queue = remaining

        if self._render_queue:
            self._render_timer.start(35)

    def _process_render_queue(self):
        if not self.isVisible() or not self.is_loaded or not self._render_queue:
            return
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or tab_doc != self._current_tab_doc:
            return

        if hasattr(tab_doc, '_render_worker') and tab_doc._render_worker and tab_doc._render_worker.isRunning():
            try:
                self._render_timer.start(50)
            except Exception:
                pass
            return

        # Batch render 2 pages per tick to keep UI 60fps smooth
        for _ in range(2):
            if not self._render_queue:
                break
            page_idx = self._render_queue.pop(0)
            if page_idx not in self._rendered_pages:
                self.update_thumbnail(page_idx)

        if self._render_queue:
            self._render_timer.start(35)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.is_loaded:
            self.load_thumbnails_lazy()
        # Panel yeniden gösterildiğinde geçerli sayfayı seçili getir
        try:
            tab_doc = self.main_window.get_current_tab_doc()
            if tab_doc and tab_doc.doc is not None:
                self.select_page(tab_doc.current_page_idx)
        except Exception:
            pass

    def update_thumbnail(self, page_idx: int):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or tab_doc.doc is None:
            return
        if hasattr(tab_doc, '_render_worker') and tab_doc._render_worker and tab_doc._render_worker.isRunning():
            if hasattr(self, '_render_timer') and not self._render_timer.isActive():
                self._render_timer.start(50)
            return
        if not self.is_loaded or page_idx < 0 or page_idx >= self.list_widget.count():
            return
        if not hasattr(tab_doc, 'page_positions') or page_idx not in tab_doc.page_positions:
            return

        pinfo = tab_doc.page_positions[page_idx]
        thumb_w = 100
        thumb_h = max(10, int(100 * (pinfo['height'] / max(1.0, pinfo['width']))))

        laser = getattr(tab_doc, 'laser_pointer_item', None)
        was_laser_vis = False
        try:
            if laser and laser.isVisible():
                was_laser_vis = True
                laser.setVisible(False)
        except Exception:
            laser = None

        sel_item = getattr(tab_doc, 'selection_item', None)
        was_sel_vis = False
        try:
            if sel_item and sel_item.isVisible():
                was_sel_vis = True
                sel_item.setVisible(False)
        except Exception:
            sel_item = None

        ribbon = None
        was_ribbon_vis = False
        try:
            ribbon = getattr(tab_doc, 'bookmark_ribbon_items', {}).get(page_idx, None)
            if ribbon and ribbon.isVisible():
                was_ribbon_vis = True
                ribbon.setVisible(False)
        except Exception:
            ribbon = None

        # Seçili öğelerin mavi kesikli çizgilerinin ve tutamaçlarının küçük resme yansımasını engelle
        selected_items = []
        try:
            if tab_doc.scene:
                selected_items = tab_doc.scene.selectedItems()
                for sit in selected_items:
                    sit.setSelected(False)
        except Exception:
            selected_items = []

        src_rect = QRectF(pinfo.get('left', 0), pinfo['top'], pinfo['width'], pinfo['height'])

        hidden_proxies = []
        for prx in list(getattr(tab_doc, 'interactive_form_proxies', [])):
            try:
                if prx and prx.isVisible():
                    prx.setVisible(False)
                    hidden_proxies.append(prx)
            except Exception:
                pass

        has_valid_item_pix = False
        if pinfo.get('item'):
            try:
                has_valid_item_pix = not pinfo['item'].pixmap().isNull()
            except (RuntimeError, AttributeError):
                has_valid_item_pix = False

        try:
            page_drawings = [d for d in getattr(tab_doc, 'drawings', []) if d.get('page') == page_idx]
            if not page_drawings:
                if has_valid_item_pix:
                    try:
                        pix = pinfo['item'].pixmap().scaled(thumb_w, thumb_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                        img = pix.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                    except Exception:
                        img = None
                else:
                    if 0 <= page_idx < len(tab_doc.doc):
                        try:
                            page = tab_doc.doc[page_idx]
                            p_w = max(1.0, page.rect.width)
                            scale = float(thumb_w) / p_w
                            mat = fitz.Matrix(scale, scale)
                            pix = page.get_pixmap(matrix=mat, alpha=False)
                            base_img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
                            img = base_img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                        except Exception:
                            img = None
            elif has_valid_item_pix:
                # Sayfa sahnede aktif çizilmiş ve canlı çizimler var, sahneden render et
                img = QImage(thumb_w, thumb_h, QImage.Format.Format_ARGB32_Premultiplied)
                img.fill(QColor(255, 255, 255))
                painter = QPainter(img)
                if painter.isActive():
                    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                    tab_doc.scene.render(painter, QRectF(0, 0, thumb_w, thumb_h), src_rect)
                    painter.end()
            else:
                # Sayfa ekranda değil veya pixmap null:
                # 1. PyMuPDF ile taban sayfayı 100px ölçeğinde anında ve ultra hafif render et
                if 0 <= page_idx < len(tab_doc.doc):
                    page = tab_doc.doc[page_idx]
                    p_w = max(1.0, page.rect.width)
                    scale = float(thumb_w) / p_w
                    mat = fitz.Matrix(scale, scale)
                    pix = page.get_pixmap(matrix=mat, alpha=False)
                    base_img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
                    img = base_img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

                # 2. Sayfa üzerindeki çizim ve medya elemanlarını (tablo, görsel, emoji, ses, video, çizim) sahneden çiz
                page_drawings = [d for d in getattr(tab_doc, 'drawings', []) if d.get('page') == page_idx]
                if page_drawings:
                    bg_rect = pinfo.get('bg_rect')
                    was_bg_vis = False
                    try:
                        if bg_rect and bg_rect.isVisible():
                            was_bg_vis = True
                            bg_rect.setVisible(False)
                    except Exception:
                        bg_rect = None

                    pix_item = pinfo.get('item')
                    was_pix_vis = False
                    try:
                        if pix_item and pix_item.isVisible():
                            was_pix_vis = True
                            pix_item.setVisible(False)
                    except Exception:
                        pix_item = None

                    painter = QPainter(img)
                    if painter.isActive():
                        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                        try:
                            tab_doc.scene.render(painter, QRectF(0, 0, thumb_w, thumb_h), src_rect)
                        finally:
                            painter.end()
                    if bg_rect and was_bg_vis:
                        try:
                            bg_rect.setVisible(True)
                        except Exception:
                            pass
                    if pix_item and was_pix_vis:
                        try:
                            pix_item.setVisible(True)
                        except Exception:
                            pass
        except Exception:
            img = None
        finally:
            for prx in hidden_proxies:
                try:
                    prx.setVisible(True)
                except Exception:
                    pass
            if laser and was_laser_vis:
                try:
                    laser.setVisible(True)
                except Exception:
                    pass
            if sel_item and was_sel_vis:
                try:
                    sel_item.setVisible(True)
                except Exception:
                    pass
            if ribbon and was_ribbon_vis:
                try:
                    ribbon.setVisible(True)
                except Exception:
                    pass
            for sit in selected_items:
                try:
                    sit.setSelected(True)
                except Exception:
                    pass

        if img is None:
            return

        # Ham resmi önbelleğe al
        self._raw_thumb_images[page_idx] = img.copy()

        item = self.list_widget.item(page_idx)
        if item:
            pixmap = QPixmap.fromImage(img)
            bookmarked_pages = self.get_bookmarked_pages()
            is_bm = page_idx in bookmarked_pages
            if is_bm:
                pixmap = self._draw_bookmark_ribbon_badge(pixmap)
                item.setToolTip(LanguageManager.tr("ui_sayfa_yer_imi_ekli_2", value=page_idx + 1))
            else:
                item.setToolTip(LanguageManager.tr("ui_sayfa_3", value=page_idx + 1))
            item.setIcon(QIcon(pixmap))
            lbl = f"{page_idx + 1}"
            try:
                if hasattr(tab_doc.doc[page_idx], 'get_label'):
                    pl = tab_doc.doc[page_idx].get_label()
                    if pl and pl != str(page_idx + 1):
                        lbl = f"{page_idx + 1} ({pl})"
            except Exception:
                pass
            if item.text() != lbl:
                item.setText(lbl)
            self.list_widget.viewport().update()
        self._rendered_pages.add(page_idx)

    def update_all_thumbnails(self):
        tab_doc = self.main_window.get_current_tab_doc()
        if not tab_doc or not self.is_loaded:
            return
        for page_idx in range(self.list_widget.count()):
            self.update_thumbnail(page_idx)

    def select_page(self, page_idx):
        if not self.is_loaded or page_idx < 0 or page_idx >= self.list_widget.count():
            return
        self.list_widget.blockSignals(True)
        self.list_widget.setCurrentRow(page_idx)
        item = self.list_widget.item(page_idx)
        if item and self.isVisible():
            self.list_widget.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
        self.list_widget.blockSignals(False)

        # Prioritize rendering this page's thumbnail if not yet rendered
        if page_idx not in self._rendered_pages:
            self.update_thumbnail(page_idx)



# --- 11. SÜRÜKLE-BIRAK DESTEKLİ TAB BİLEŞENİ ---
class AuraTabWidget(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.tabBar().setAcceptDrops(True)
        self.tabBar().installEventFilter(self)

    def eventFilter(self, source, event):
        if source == self.tabBar():
            if event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
                if event.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith('.pdf') for u in event.mimeData().urls()):
                    event.acceptProposedAction()
                    return True
            elif event.type() == QEvent.Type.Drop:
                if event.mimeData().hasUrls():
                    pdf_urls = [u for u in event.mimeData().urls() if u.toLocalFile().lower().endswith('.pdf')]
                    if pdf_urls:
                        win = self.window()
                        if hasattr(win, 'handle_dropped_urls'):
                            win.handle_dropped_urls(pdf_urls)
                            event.acceptProposedAction()
                            return True
        return super().eventFilter(source, event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith('.pdf') for u in event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith('.pdf') for u in event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            pdf_urls = [u for u in event.mimeData().urls() if u.toLocalFile().lower().endswith('.pdf')]
            if pdf_urls:
                win = self.window()
                if hasattr(win, 'handle_dropped_urls'):
                    win.handle_dropped_urls(pdf_urls)
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.count() == 0:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

            w = self.width()
            h = self.height()
            cx = w / 2.0
            cy = h / 2.0

            # Uygulama Logosu
            logo_size = 112
            logo_pix = AuraIconFactory.pixmap_app(logo_size)
            if not logo_pix.isNull():
                p.drawPixmap(int(cx - logo_size / 2.0), int(cy - logo_size / 2.0 - 45), logo_pix)

            # Başlık
            p.setPen(QColor("#f0f0f0"))
            p.setFont(QFont(ui_font_family(), 15, QFont.Weight.DemiBold))
            title_rect = QRectF(0, cy + 25, w, 28)
            p.drawText(title_rect, Qt.AlignmentFlag.AlignCenter, "AuraPDF")

            # Açıklama / İpucu
            p.setPen(QColor("#858585"))
            p.setFont(QFont(ui_font_family(), 11))
            hint_rect = QRectF(0, cy + 55, w, 28)
            text = LanguageManager.tr("empty_tab_hint")
            p.drawText(hint_rect, Qt.AlignmentFlag.AlignCenter, text)
            p.end()



# --- 12. AURA METİN ARAMA ÇUBUĞU (SEARCH BAR) ---
class AuraSearchBar(QFrame):
    def __init__(self, parent_viewer):
        super().__init__(parent_viewer)
        self.viewer = parent_viewer
        self.setObjectName("AuraSearchBar")
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(5)

        # Search icon
        lbl_icon = QLabel()
        lbl_icon.setPixmap(AuraIconFactory.icon_search().pixmap(14, 14))
        lbl_icon.setStyleSheet("border: none; background: transparent; padding-left: 2px;")
        layout.addWidget(lbl_icon)

        # Search line edit
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText(LanguageManager.tr("search_placeholder"))
        self.txt_search.textChanged.connect(self._on_text_changed)
        self.txt_search.installEventFilter(self)
        layout.addWidget(self.txt_search)

        # Count label
        self.lbl_count = QLabel("0 / 0")
        layout.addWidget(self.lbl_count)

        # Prev button
        self.btn_prev = QToolButton()
        self.btn_prev.setText("▲")
        self.btn_prev.setToolTip(LanguageManager.tr("search_prev_tip"))
        self.btn_prev.clicked.connect(self.find_prev)
        layout.addWidget(self.btn_prev)

        # Next button
        self.btn_next = QToolButton()
        self.btn_next.setText("▼")
        self.btn_next.setToolTip(LanguageManager.tr("search_next_tip"))
        self.btn_next.clicked.connect(self.find_next)
        layout.addWidget(self.btn_next)

        # Case sensitivity toggle button
        self.btn_case = QToolButton()
        self.btn_case.setText("Aa")
        self.btn_case.setCheckable(True)
        self.btn_case.setToolTip(LanguageManager.tr("search_case_tip"))
        self.btn_case.toggled.connect(lambda: self.do_search(reset_index=True))
        layout.addWidget(self.btn_case)

        # Close button
        self.btn_close = QToolButton()
        self.btn_close.setIcon(AuraIconFactory.icon_close())
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setToolTip(LanguageManager.tr("search_close_tip"))
        self.btn_close.clicked.connect(self.hide_search)
        layout.addWidget(self.btn_close)

        # Debounce timer for smooth typing
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(150)
        self.search_timer.timeout.connect(lambda: self.do_search(reset_index=True))

        self.hide()

    def apply_theme(self, theme_name: str = "dark", spec: Optional[dict] = None):
        if not spec:
            return
        bg = spec.get("tb_bg", "#252526")
        border = spec.get("tb_border", "#3c3c3c")
        page_bg = spec.get("page_bg", "#1e1e1e")
        text = spec.get("main_text", "#f0f0f0")
        accent = spec.get("accent", "#388bfd")
        btn_hover = spec.get("btn_hover", "#383838")
        tab_text = spec.get("tab_text", "#aaaaaa")

        self.setStyleSheet(f"""
            QFrame#AuraSearchBar, QFrame#AuraSearchBar {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            QLineEdit {{
                background-color: {page_bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 13px;
                min-width: 170px;
                selection-background-color: {accent};
            }}
            QLineEdit:focus {{
                border: 1px solid {accent};
            }}
            QLabel {{
                color: {tab_text};
                font-size: 12px;
                font-weight: 500;
                padding: 0 4px;
            }}
            QToolButton {{
                background-color: transparent;
                color: {tab_text};
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 3px;
                min-width: 24px;
                min-height: 24px;
                font-size: 12px;
                font-weight: bold;
            }}
            QToolButton:hover {{
                background-color: {btn_hover};
                color: #ffffff;
                border: 1px solid {border};
            }}
            QToolButton:pressed {{
                background-color: {accent};
                color: #ffffff;
            }}
            QToolButton:checked {{
                background-color: {accent};
                color: #ffffff;
                border: 1px solid {accent};
            }}
        """)
        if hasattr(self, 'btn_close'):
            self.btn_close.setIcon(AuraIconFactory.icon_close(text))

    def show_search(self):
        self.reposition()
        self.show()
        self.raise_()
        self.txt_search.setFocus()
        self.txt_search.selectAll()
        if self.txt_search.text().strip():
            self.do_search(reset_index=False)

    def hide_search(self):
        self.hide()
        tab_doc = self.viewer.get_current_tab_doc()
        if tab_doc:
            tab_doc.clear_search_highlights()
            tab_doc.view.setFocus()

    def reposition(self):
        w = max(360, self.sizeHint().width())
        h = max(38, self.sizeHint().height())
        x = max(10, self.viewer.width() - w - 24)
        self.setGeometry(x, 8, w, h)

    def _on_text_changed(self, text):
        self.search_timer.start()

    def do_search(self, reset_index=True):
        tab_doc = self.viewer.get_current_tab_doc()
        query = self.txt_search.text().strip()
        if not tab_doc or not tab_doc.doc or not query:
            if tab_doc:
                tab_doc.clear_search_highlights()
            self.lbl_count.setText("0 / 0")
            self.lbl_count.setStyleSheet("color: #aaaaaa;")
            return

        case_sens = self.btn_case.isChecked()
        count = tab_doc.perform_search(query, case_sensitive=case_sens)
        if count == 0:
            self.lbl_count.setText(LanguageManager.tr("search_no_results"))
            self.lbl_count.setStyleSheet("color: #ff6b6b; font-weight: bold;")
        else:
            curr = tab_doc.search_current_idx + 1
            self.lbl_count.setText(f"{curr} / {count}")
            self.lbl_count.setStyleSheet("color: #4caf50; font-weight: bold;")

    def find_next(self):
        tab_doc = self.viewer.get_current_tab_doc()
        if not tab_doc or not tab_doc.search_results:
            self.do_search()
            return
        idx = tab_doc.next_search_match()
        if idx >= 0:
            count = len(tab_doc.search_results)
            self.lbl_count.setText(f"{idx + 1} / {count}")
            self.lbl_count.setStyleSheet("color: #4caf50; font-weight: bold;")

    def find_prev(self):
        tab_doc = self.viewer.get_current_tab_doc()
        if not tab_doc or not tab_doc.search_results:
            self.do_search()
            return
        idx = tab_doc.prev_search_match()
        if idx >= 0:
            count = len(tab_doc.search_results)
            self.lbl_count.setText(f"{idx + 1} / {count}")
            self.lbl_count.setStyleSheet("color: #4caf50; font-weight: bold;")

    def eventFilter(self, source, event):
        if source == self.txt_search and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.find_prev()
                else:
                    self.find_next()
                return True
            elif event.key() == Qt.Key.Key_Escape:
                self.hide_search()
                return True
        return super().eventFilter(source, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide_search()
            event.accept()
            return
        super().keyPressEvent(event)

# AuraPDF Marka İsimlendirmesi ile Geriye Dönük Uyumluluk Takma Adları (Aliases)

# Modern Stepper / SpinBox Bileşenleri
