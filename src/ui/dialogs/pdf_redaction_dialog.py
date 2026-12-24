"""
AuraPDF - Kalıcı Karartma & Hassas Veri Temizleme (PDF Redaction & Sanitization)
================================================================================
Hassas verileri (T.C. Kimlik, Telefon, E-Posta, IBAN/Kart ve özel kelimeler)
PDF belgesinden fiziksel ve geri alınamaz biçimde kazıyan güvenlik aracı.
"""

import os
import re
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QTabWidget, QWidget, QFrame, QSplitter,
    QScrollArea, QCheckBox, QLineEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QComboBox, QRadioButton, QButtonGroup, QStyle
)
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPixmap, QImage, QColor, QPainter, QPen, QBrush

import pymupdf as fitz
from src.core.i18n import LanguageManager
from src.core.pdf_protection import open_copy, save_options
from src.ui.dialog_theme import apply_dialog_theme, AuraInfoCard
from src.ui.icons import AuraIconFactory


class RedactPreviewLabel(QLabel):
    """Kullanıcının fareyle serbest dikdörtgen çizip alan karartabilmesini sağlayan etiket."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.start_pos = None
        self.current_pos = None
        self.is_drawing = False
        self.page_idx = 0
        self.rects_by_page = {}  # sayfa -> [(x0, y0, x1, y1)], sayfanın ekranda görünen koordinatlarında
        self.scale_x = 1.0
        self.scale_y = 1.0
        self.base_pixmap = None

    @property
    def manual_rects(self):
        """Görüntülenen sayfada çizilmiş kutular; diğer sayfalarınki rects_by_page içinde korunur."""
        return self.rects_by_page.setdefault(self.page_idx, [])

    def _image_origin(self):
        """Etiket sayfadan genişse Qt görüntüyü ortalar; görüntünün etiket içindeki sol üst köşesi."""
        return QStyle.alignedRect(
            self.layoutDirection(), self.alignment(), self.base_pixmap.size(), self.contentsRect()
        ).topLeft()

    def set_page_pixmap(self, pixmap, page_w, page_h, page_idx=0):
        self.page_idx = page_idx
        self.base_pixmap = pixmap
        self.setPixmap(pixmap)
        if pixmap.width() > 0 and pixmap.height() > 0:
            self.scale_x = page_w / pixmap.width()
            self.scale_y = page_h / pixmap.height()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.base_pixmap:
            self.start_pos = event.position().toPoint()
            self.current_pos = self.start_pos
            self.is_drawing = True
            self.update()

    def mouseMoveEvent(self, event):
        if self.is_drawing:
            self.current_pos = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.is_drawing:
            self.is_drawing = False
            p1 = self.start_pos
            p2 = event.position().toPoint()
            if p1 and p2:
                origin = self._image_origin()
                p1, p2 = p1 - origin, p2 - origin
                x0 = max(0, min(p1.x(), p2.x())) * self.scale_x
                y0 = max(0, min(p1.y(), p2.y())) * self.scale_y
                x1 = min(self.base_pixmap.width(), max(p1.x(), p2.x())) * self.scale_x
                y1 = min(self.base_pixmap.height(), max(p1.y(), p2.y())) * self.scale_y
                if (x1 - x0) > 5 and (y1 - y0) > 5:
                    self.manual_rects.append((x0, y0, x1, y1))
            self.start_pos = None
            self.current_pos = None
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.base_pixmap:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Daha önce eklenen manuel alanlar
        origin = self._image_origin()
        for (x0, y0, x1, y1) in self.manual_rects:
            rx0 = origin.x() + x0 / self.scale_x
            ry0 = origin.y() + y0 / self.scale_y
            rw = (x1 - x0) / self.scale_x
            rh = (y1 - y0) / self.scale_y
            painter.setPen(QPen(QColor("#ef4444"), 2))
            painter.setBrush(QBrush(QColor(239, 68, 68, 120)))
            painter.drawRect(QRectF(rx0, ry0, rw, rh))

        # Çizilmekte olan dikdörtgen
        if self.is_drawing and self.start_pos and self.current_pos:
            x = min(self.start_pos.x(), self.current_pos.x())
            y = min(self.start_pos.y(), self.current_pos.y())
            w = abs(self.current_pos.x() - self.start_pos.x())
            h = abs(self.current_pos.y() - self.start_pos.y())
            painter.setPen(QPen(QColor("#38bdf8"), 2, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(QColor(56, 189, 248, 80)))
            painter.drawRect(QRectF(x, y, w, h))

        painter.end()


class PDFRedactionDialog(QDialog):
    def __init__(self, main_window=None, parent=None, *args, **kwargs):
        parent_widget = parent if isinstance(parent, QWidget) else (main_window if isinstance(main_window, QWidget) else None)
        super().__init__(parent_widget)
        self.main_window = main_window
        self.setWindowTitle(LanguageManager.tr("redact_title"))
        self.setWindowIcon(AuraIconFactory.icon_redact())
        self.resize(1200, 800)
        self.setMinimumSize(1020, 680)
        self.setSizeGripEnabled(True)

        self.tab_doc = None
        self.doc = None
        self.file_path = ""
        self.current_page = 0
        self.detected_items = []  # [{page, text, rect, type, checked}]

        if hasattr(self.main_window, 'get_current_tab_doc'):
            self.tab_doc = self.main_window.get_current_tab_doc()
        elif hasattr(self.main_window, 'doc'):
            self.tab_doc = self.main_window

        if self.tab_doc and getattr(self.tab_doc, 'doc', None):
            self.doc = self.tab_doc.doc
            self.file_path = getattr(self.tab_doc, 'file_path', "")
            self.current_page = getattr(self.tab_doc, 'current_page_idx', 0)
        elif hasattr(self.main_window, 'page_count'):
            self.doc = self.main_window

        self._init_ui()
        self._apply_style()

        if self.doc:
            self._render_current_page()
            self._auto_detect_sensitive_data()

    def _apply_style(self):
        from src.ui.dialog_theme import THEME_PALETTES, get_current_theme
        theme = get_current_theme(self.main_window or self)
        pal = THEME_PALETTES.get(theme, THEME_PALETTES["gray"])
        apply_dialog_theme(self, self.main_window, extra_css=f"""
            QTabWidget::pane {{
                border: 1px solid {pal['border']};
                background-color: {pal['card']};
                border-radius: 8px;
                top: -1px;
            }}
            QTabBar::tab {{
                background-color: transparent;
                color: {pal['muted']};
                font-size: 13px;
                font-weight: 600;
                padding: 10px 24px;
                margin-right: 6px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                border: 1px solid transparent;
                border-bottom: 2px solid transparent;
            }}
            QTabBar::tab:hover {{
                color: {pal['text']};
                background-color: rgba(255, 255, 255, 0.05);
            }}
            QTabBar::tab:selected {{
                color: {pal['accent']};
                font-weight: 700;
                background-color: {pal['card']};
                border: 1px solid {pal['border']};
                border-bottom: 2.5px solid {pal['accent']};
            }}
            QFrame.card {{
                border-radius: 8px;
                padding: 12px;
            }}
            QPushButton#DangerBtn {{
                background-color: #ef4444;
                color: #ffffff;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
            }}
            QPushButton#DangerBtn:hover {{
                background-color: #dc2626;
            }}
            QPushButton#PrimaryBtn {{
                background-color: {pal['accent']};
                color: #ffffff;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
            }}
            QPushButton#PrimaryBtn:hover {{
                background-color: {pal['accent_hover']};
            }}
            QTableWidget {{
                border: 1px solid {pal['border']};
                background-color: {pal['card']};
                gridline-color: {pal['border']};
                border-radius: 6px;
            }}
            QHeaderView::section {{
                background-color: {pal['bg']};
                color: {pal['text']};
                border: 1px solid {pal['border']};
                padding: 6px 8px;
                font-weight: bold;
                font-size: 12px;
            }}
            QScrollArea {{
                border: 1px solid {pal['border']};
                border-radius: 6px;
            }}
        """)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Üst Başlık & Açıklama
        header_card = AuraInfoCard(
            text=LanguageManager.tr("redact_banner_sub"),
            title=LanguageManager.tr("redact_banner_title"),
            icon_type="redact",
            parent=self
        )
        root.addWidget(header_card)

        # Ana Bölücü (Sol Ayarlar & Algılama, Sağ Canlı Önizleme)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ---------------- SOL PANEL: AYARLAR VE LİSTE ----------------
        left_panel = QWidget()
        lp_layout = QVBoxLayout(left_panel)
        lp_layout.setContentsMargins(0, 0, 0, 0)
        lp_layout.setSpacing(10)

        self.tabs = QTabWidget()
        lp_layout.addWidget(self.tabs, 1)

        # Sekme 1: Otomatik Veri Algılama
        tab_auto = QWidget()
        self._build_auto_tab(tab_auto)
        self.tabs.addTab(tab_auto, LanguageManager.tr("redact_tab_auto"))

        # Sekme 2: Karartma Stili ve Ayarları
        tab_style = QWidget()
        self._build_style_tab(tab_style)
        self.tabs.addTab(tab_style, LanguageManager.tr("redact_tab_appearance"))

        # Sekme 3: Belge Üstveri Temizliği
        tab_clean = QWidget()
        self._build_sanitize_tab(tab_clean)
        self.tabs.addTab(tab_clean, LanguageManager.tr("redact_tab_sanitize"))

        splitter.addWidget(left_panel)

        # ---------------- SAĞ PANEL: CANLI ÖNİZLEME ----------------
        right_panel = QWidget()
        rp_layout = QVBoxLayout(right_panel)
        rp_layout.setContentsMargins(0, 0, 0, 0)
        rp_layout.setSpacing(8)

        # Sayfa Gezintisi
        nav_box = QHBoxLayout()
        btn_prev = QPushButton(LanguageManager.tr('prev_page'))
        btn_prev.setIcon(AuraIconFactory.icon_chevron_left())
        btn_prev.clicked.connect(self._prev_page)
        nav_box.addWidget(btn_prev)

        self.lbl_page_info = QLabel(LanguageManager.tr("page_info_format", current=self.current_page + 1, total=len(self.doc) if self.doc else 1))
        self.lbl_page_info.setStyleSheet("font-weight: bold; ")
        nav_box.addWidget(self.lbl_page_info)

        btn_next = QPushButton(LanguageManager.tr('next_page'))
        btn_next.setIcon(AuraIconFactory.icon_chevron_right())
        btn_next.clicked.connect(self._next_page)
        nav_box.addWidget(btn_next)

        nav_box.addStretch()

        btn_clear_manual = QPushButton(LanguageManager.tr("redact_clear_manual"))
        btn_clear_manual.clicked.connect(self._clear_manual_rects)
        nav_box.addWidget(btn_clear_manual)

        rp_layout.addLayout(nav_box)

        hint_lbl = QLabel(LanguageManager.tr("redact_hint"))
        hint_lbl.setStyleSheet(" font-size: 11px;")
        rp_layout.addWidget(hint_lbl)

        self.scroll_preview = QScrollArea()
        self.scroll_preview.setWidgetResizable(True)
        self.preview_label = RedactPreviewLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll_preview.setWidget(self.preview_label)
        rp_layout.addWidget(self.scroll_preview, 1)

        splitter.addWidget(right_panel)
        splitter.setSizes([450, 550])

        root.addWidget(splitter, 1)

        # ---------------- ALT EYLEM BUTONLARI ----------------
        bottom_bar = QHBoxLayout()
        bottom_bar.addStretch()

        btn_cancel = QPushButton(LanguageManager.tr("btn_cancel_settings"))
        btn_cancel.clicked.connect(self.reject)
        bottom_bar.addWidget(btn_cancel)

        self.btn_save_as = QPushButton(LanguageManager.tr("redact_btn_save_as"))
        self.btn_save_as.setObjectName("SecondaryBtn")
        self.btn_save_as.clicked.connect(self._apply_redactions_save_as)
        bottom_bar.addWidget(self.btn_save_as)

        self.btn_apply = QPushButton(LanguageManager.tr("redact_btn_apply"))
        self.btn_apply.setObjectName("DangerBtn")
        self.btn_apply.clicked.connect(self._apply_redactions_current)
        bottom_bar.addWidget(self.btn_apply)

        root.addLayout(bottom_bar)

    # -------------------------------------------------------------------
    # SEKME 1: OTOMATİK VERİ ALGILAMA
    # -------------------------------------------------------------------
    def _build_auto_tab(self, parent):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        grp = QFrame()
        grp.setProperty("class", "card")
        g_lay = QVBoxLayout(grp)
        g_lay.setSpacing(6)

        self.chk_tc = QCheckBox(LanguageManager.tr("redact_tc"))
        self.chk_tc.setChecked(True)
        g_lay.addWidget(self.chk_tc)

        self.chk_phone = QCheckBox(LanguageManager.tr("redact_phone"))
        self.chk_phone.setChecked(True)
        g_lay.addWidget(self.chk_phone)

        self.chk_email = QCheckBox(LanguageManager.tr("redact_email"))
        self.chk_email.setChecked(True)
        g_lay.addWidget(self.chk_email)

        self.chk_iban = QCheckBox(LanguageManager.tr("redact_iban"))
        self.chk_iban.setChecked(True)
        g_lay.addWidget(self.chk_iban)

        # Özel Arama
        h_custom = QHBoxLayout()
        h_custom.addWidget(QLabel(LanguageManager.tr("redact_custom_word")))
        self.txt_custom_search = QLineEdit()
        self.txt_custom_search.setPlaceholderText(LanguageManager.tr("redact_custom_placeholder"))
        h_custom.addWidget(self.txt_custom_search)
        g_lay.addLayout(h_custom)

        # Kapsam
        scope_lay = QHBoxLayout()
        scope_lay.addWidget(QLabel(LanguageManager.tr("redact_scope")))
        self.rb_all_pages = QRadioButton(LanguageManager.tr("redact_all_pages"))
        self.rb_all_pages.setChecked(True)
        self.rb_curr_page = QRadioButton(LanguageManager.tr("redact_curr_page"))
        scope_group = QButtonGroup(self)
        scope_group.addButton(self.rb_all_pages)
        scope_group.addButton(self.rb_curr_page)
        scope_lay.addWidget(self.rb_all_pages)
        scope_lay.addWidget(self.rb_curr_page)
        g_lay.addLayout(scope_lay)

        btn_rescan = QPushButton(LanguageManager.tr("redact_scan_sensitive"))
        btn_rescan.setObjectName("PrimaryBtn")
        btn_rescan.clicked.connect(self._auto_detect_sensitive_data)
        g_lay.addWidget(btn_rescan)

        layout.addWidget(grp)

        self.lbl_found_count = QLabel(LanguageManager.tr("redact_found_count", count=0))
        self.lbl_found_count.setStyleSheet("font-weight: bold; ")
        layout.addWidget(self.lbl_found_count)

        self.tbl_items = QTableWidget(0, 4)
        self.tbl_items.setHorizontalHeaderLabels([LanguageManager.tr("tbl_select"), LanguageManager.tr("tbl_page"), LanguageManager.tr("tbl_category"), LanguageManager.tr("tbl_text_data")])
        self.tbl_items.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_items.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_items.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_items.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl_items.cellClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tbl_items, 1)

    # -------------------------------------------------------------------
    # SEKME 2: GÖRÜNÜM & DAMGA
    # -------------------------------------------------------------------
    def _build_style_tab(self, parent):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        card = QFrame()
        card.setProperty("class", "card")
        c_lay = QVBoxLayout(card)
        c_lay.setSpacing(10)

        c_lay.addWidget(QLabel(f"<b>{LanguageManager.tr('redact_color_label')}</b>"))
        self.cmb_color = QComboBox()
        self.cmb_color.addItem(LanguageManager.tr("redact_col_black"), (0, 0, 0))
        self.cmb_color.addItem(LanguageManager.tr("redact_col_white"), (1, 1, 1))
        self.cmb_color.addItem(LanguageManager.tr("redact_col_gray"), (0.5, 0.5, 0.5))
        self.cmb_color.addItem(LanguageManager.tr("redact_col_red"), (0.8, 0.1, 0.1))
        c_lay.addWidget(self.cmb_color)

        c_lay.addSpacing(6)
        c_lay.addWidget(QLabel(f"<b>{LanguageManager.tr('redact_overlay_label')}</b>"))
        self.cmb_overlay_text = QComboBox()
        self.cmb_overlay_text.setEditable(True)
        self.cmb_overlay_text.addItem("")  # Boş
        self.cmb_overlay_text.addItem(LanguageManager.tr("redact_stamp_hidden"))
        self.cmb_overlay_text.addItem(LanguageManager.tr("redact_stamp_censored"))
        self.cmb_overlay_text.addItem("[REDACTED]")
        self.cmb_overlay_text.addItem(LanguageManager.tr("redact_stamp_privacy"))
        c_lay.addWidget(self.cmb_overlay_text)

        c_lay.addSpacing(6)
        desc = QLabel(LanguageManager.tr("redact_color_stamp_desc"))
        desc.setStyleSheet(" font-size: 11px;")
        c_lay.addWidget(desc)

        c_lay.addStretch()
        layout.addWidget(card)

    # -------------------------------------------------------------------
    # SEKME 3: BELGE ÜSTVERİ & EK TEMİZLİĞİ (SANITIZATION)
    # -------------------------------------------------------------------
    def _build_sanitize_tab(self, parent):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        card = QFrame()
        card.setProperty("class", "card")
        c_lay = QVBoxLayout(card)
        c_lay.setSpacing(10)

        c_lay.addWidget(QLabel(f"<b>{LanguageManager.tr('redact_clean_title')}</b>"))
        self.chk_clean_meta = QCheckBox(LanguageManager.tr("redact_clean_meta"))
        self.chk_clean_meta.setChecked(True)
        c_lay.addWidget(self.chk_clean_meta)

        self.chk_clean_attachments = QCheckBox(LanguageManager.tr("redact_clean_attachments"))
        self.chk_clean_attachments.setChecked(True)
        c_lay.addWidget(self.chk_clean_attachments)

        self.chk_clean_links = QCheckBox(LanguageManager.tr("redact_clean_links"))
        c_lay.addWidget(self.chk_clean_links)

        c_lay.addSpacing(8)
        warning = AuraInfoCard(
            text=LanguageManager.tr("redact_clean_warning"),
            is_warning=True,
            parent=self
        )
        c_lay.addWidget(warning)

        c_lay.addStretch()
        layout.addWidget(card)

    # -------------------------------------------------------------------
    # SAYFA VE GÖRSELLEŞTİRME
    # -------------------------------------------------------------------
    def _render_current_page(self):
        if not self.doc or len(self.doc) == 0:
            return

        total = len(self.doc)
        self.lbl_page_info.setText(LanguageManager.tr("ui_sayfa_4", value=self.current_page + 1, total=total))

        page = self.doc[self.current_page]
        rect = page.rect
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
        qimg = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        self.preview_label.set_page_pixmap(QPixmap.fromImage(qimg), rect.width, rect.height, self.current_page)

    def _prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self._render_current_page()

    def _next_page(self):
        if self.doc and self.current_page + 1 < len(self.doc):
            self.current_page += 1
            self._render_current_page()

    def _clear_manual_rects(self):
        self.preview_label.manual_rects.clear()
        self.preview_label.update()

    # -------------------------------------------------------------------
    # HASSAS VERİ ARAMA (SCAN)
    # -------------------------------------------------------------------
    def _auto_detect_sensitive_data(self):
        if not self.doc:
            return

        self.detected_items.clear()
        self.tbl_items.setRowCount(0)

        # Regex kalıpları
        PATTERNS = []
        if self.chk_tc.isChecked():
            PATTERNS.append((LanguageManager.tr("link_kind_tc"), re.compile(r'\b[1-9]\d{10}\b')))
        if self.chk_phone.isChecked():
            PATTERNS.append((LanguageManager.tr("link_kind_phone"), re.compile(r'(?:\+90|0)?\s*[5]\d{2}[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}')))
        if self.chk_email.isChecked():
            PATTERNS.append((LanguageManager.tr("link_kind_email"), re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')))
        if self.chk_iban.isChecked():
            PATTERNS.append(("IBAN", re.compile(r'\bTR\d{2}\s*(?:\d{4}\s*){5}\d{2}\b', re.IGNORECASE)))
            PATTERNS.append((LanguageManager.tr("redact_cat_credit_card"), re.compile(r'\b(?:\d{4}[-\s]?){3}\d{4}\b')))

        custom_word = self.txt_custom_search.text().strip()
        if custom_word:
            PATTERNS.append((LanguageManager.tr("redact_cat_custom_term"), re.compile(re.escape(custom_word), re.IGNORECASE)))

        pages_to_scan = [self.current_page] if self.rb_curr_page.isChecked() else list(range(len(self.doc)))

        for p_idx in pages_to_scan:
            page = self.doc[p_idx]
            page_text = page.get_text("text")

            for cat_name, pattern in PATTERNS:
                for m in pattern.finditer(page_text):
                    match_str = m.group(0).strip()
                    # Koordinatları bul
                    rects = page.search_for(match_str)
                    for r in rects:
                        item = {
                            "page": p_idx,
                            "type": cat_name,
                            "text": match_str,
                            "rect": r,
                            "checked": True
                        }
                        self.detected_items.append(item)

        self.lbl_found_count.setText(LanguageManager.tr("redact_found_count", count=len(self.detected_items)))
        self.tbl_items.setRowCount(len(self.detected_items))

        for row, item in enumerate(self.detected_items):
            chk = QCheckBox()
            chk.setChecked(True)
            chk.stateChanged.connect(lambda state, r=row: self._on_item_check_changed(r, state))
            self.tbl_items.setCellWidget(row, 0, chk)

            p_item = QTableWidgetItem(f"{LanguageManager.tr('page_prefix_label')} {item['page'] + 1}")
            p_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_items.setItem(row, 1, p_item)

            t_item = QTableWidgetItem(item["type"])
            t_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_items.setItem(row, 2, t_item)

            val_item = QTableWidgetItem(item["text"])
            self.tbl_items.setItem(row, 3, val_item)

    def _on_item_check_changed(self, row, state):
        if 0 <= row < len(self.detected_items):
            self.detected_items[row]["checked"] = (state == Qt.CheckState.Checked.value)

    def _on_item_clicked(self, row, col):
        if 0 <= row < len(self.detected_items):
            item = self.detected_items[row]
            if item["page"] != self.current_page:
                self.current_page = item["page"]
                self._render_current_page()

    # -------------------------------------------------------------------
    # KALICI KARARTMA UYGULAMA (PERMANENT REDACTION)
    # -------------------------------------------------------------------
    def _execute_redactions_on_doc(self, target_doc):
        fill_color = self.cmb_color.currentData() or (0, 0, 0)
        overlay_text = self.cmb_overlay_text.currentText().strip()

        # 1. Algılanan onaylı verileri karart
        for item in self.detected_items:
            if item.get("checked", True):
                p_idx = item["page"]
                if p_idx < len(target_doc):
                    page = target_doc[p_idx]
                    page.add_redact_annot(
                        item["rect"],
                        text=overlay_text,
                        fill=fill_color,
                        text_color=(1, 1, 1) if sum(fill_color) < 1.5 else (0, 0, 0),
                        fontsize=9
                    )

        # 2. Önizlemede her sayfada elle çizilen alanları karart
        for p_idx, rects in self.preview_label.rects_by_page.items():
            if p_idx >= len(target_doc):
                continue
            page = target_doc[p_idx]
            for box in rects:
                # Kutu ekranda görünen sayfada çizildi; döndürülmüş sayfada PDF koordinatına çevrilir
                rect = fitz.Rect(box) * page.derotation_matrix
                page.add_redact_annot(
                    rect,
                    text=overlay_text,
                    fill=fill_color,
                    text_color=(1, 1, 1) if sum(fill_color) < 1.5 else (0, 0, 0),
                    fontsize=9
                )

        # 3. Tüm sayfalara kalıcı kazıma uygula. Görüntünün yalnızca karartılan pikselleri silinir:
        #    IMAGE_REMOVE, taranmış sayfada küçük bir kutu için sayfanın tamamını kaldırır.
        for p in target_doc:
            p.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)

        # 4. Üstveri & Ek Temizliği (Sanitization)
        if self.chk_clean_meta.isChecked():
            # set_metadata yalnızca standart alanları yazar; XMP ve özel alanlar (ör. Company) ayrıca silinir
            target_doc.del_xml_metadata()
            kind, value = target_doc.xref_get_key(-1, "Info")
            if kind == "xref":
                info_xref = int(value.split()[0])
                for key in target_doc.xref_get_keys(info_xref):
                    target_doc.xref_set_key(info_xref, key, "null")
            target_doc.set_metadata({
                "title": "", "author": "", "subject": "", "keywords": "",
                "creator": "", "producer": "AuraPDF Sanitizer",
                "creationDate": "", "modDate": ""
            })

        if self.chk_clean_attachments.isChecked():
            # Gömülü dosyaları kaldır
            for i in reversed(range(target_doc.embfile_count())):
                target_doc.embfile_del(i)

        if self.chk_clean_links.isChecked():
            for page in target_doc:
                for link in page.get_links():
                    if link["kind"] == fitz.LINK_URI:
                        page.delete_link(link)

    def _apply_redactions_current(self):
        reply = QMessageBox.question(
            self, LanguageManager.tr("ui_kalici_karartmayi_onayla"),
            LanguageManager.tr("ui_bu_islem_secili_hassas_verileri_belgeden"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            if self.tab_doc and hasattr(self.tab_doc, 'stop_render_worker'):
                self.tab_doc.stop_render_worker()
            self._execute_redactions_on_doc(self.doc)
            if self.tab_doc:
                # Ana görünümdeki önbellekli sayfa görüntüleri karartılmamış içeriği
                # göstermeye devam etmesin diye görünüm ve küçük resimler yenilenir.
                if hasattr(self.tab_doc, 'refresh_after_external_edit'):
                    self.tab_doc.refresh_after_external_edit()
                else:
                    self.tab_doc.set_modified(True)
            self._render_current_page()
            self.preview_label.rects_by_page.clear()
            self.detected_items.clear()
            self.tbl_items.setRowCount(0)
            QMessageBox.information(self, LanguageManager.tr("success"), LanguageManager.tr("ui_hassas_veriler_kalici_olarak_silindi_ve"))
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, LanguageManager.tr("error"), LanguageManager.tr("ui_karartma_uygulanamadi", e=e))

    def _apply_redactions_save_as(self):
        default_name = "belge_karartilmis.pdf"
        if self.file_path:
            base, ext = os.path.splitext(self.file_path)
            default_name = f"{base}_karartilmis.pdf"

        save_path, _ = QFileDialog.getSaveFileName(
            self, LanguageManager.tr("ui_karartilmis_kopya_olarak_kaydet"), default_name, LanguageManager.tr("sidebar_pdf_filter")
        )
        if not save_path:
            return

        try:
            # Kopya diskteki dosyadan değil ekrandaki belgeden alınır: kutular ona göre çizildi ve
            # kaydedilmemiş sayfa değişikliği varsa diskteki dosyada yanlış yer karartılır.
            if hasattr(self.tab_doc, 'sync_form_fields'):
                self.tab_doc.sync_form_fields()
            if hasattr(self.tab_doc, 'stop_render_worker'):
                self.tab_doc.stop_render_worker()
            password = getattr(self.tab_doc, 'open_password', "")
            copy_doc = open_copy(self.doc, password)
            protection, _note = save_options(copy_doc, getattr(self.tab_doc, 'was_protected', False), password)
            if hasattr(self.tab_doc, 'export_drawings_to_pdf'):
                self.tab_doc.export_drawings_to_pdf(copy_doc)
            if hasattr(self.tab_doc, 'rerender_visible_pages'):
                self.tab_doc.rerender_visible_pages()  # durdurulan sayfa çizimi kaldığı yerden sürer

            self._execute_redactions_on_doc(copy_doc)
            temp_path = save_path + ".tmp_save"
            copy_doc.save(temp_path, garbage=4, deflate=True, **protection)
            copy_doc.close()
            os.replace(temp_path, save_path)

            QMessageBox.information(self, LanguageManager.tr("success"), LanguageManager.tr("ui_kalici_karartilmis_guvenli_pdf_basariyla_kaydedildi", save_path=save_path))
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, LanguageManager.tr("error"), f"Kaydedilemedi:\n{e}")
