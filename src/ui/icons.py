from PyQt6.QtGui import (QIcon, QPixmap, QPainter, QColor, QPen, QBrush, 
                         QPainterPath, QPolygonF, QLinearGradient, QFont)
from PyQt6.QtCore import Qt, QPointF, QRectF, QSettings

import os
import sys
import math

def _find_app_icon_path(filename="app_icon.png"):
    candidates = [
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", filename),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", filename),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), filename),
        os.path.abspath(f"src/assets/{filename}"),
        os.path.abspath(f"assets/{filename}"),
        os.path.abspath(filename),
    ]
    if hasattr(sys, "_MEIPASS"):
        candidates.insert(0, os.path.join(sys._MEIPASS, "src", "assets", filename))
        candidates.insert(1, os.path.join(sys._MEIPASS, "assets", filename))
        candidates.insert(2, os.path.join(sys._MEIPASS, filename))

    for p in candidates:
        if os.path.exists(p):
            return p
    return None

from src.ui.icon_glyphs import install_glyph_icons, set_glyph_theme, set_icon_set
from src.core.platform.fonts import ui_font_family

# --- 5. VEKTÖREL İKON FABRİKASI ---
class AuraIconFactory:
    _cached_app_icon = None
    _cached_app_pixmap = None

    @classmethod
    def reset_app_icon_cache(cls):
        cls._cached_app_icon = None
        cls._cached_app_pixmap = None

    @staticmethod
    def _base():
        pix = QPixmap(26 * 4, 26 * 4)
        pix.setDevicePixelRatio(4.0)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        return pix, p

    _icon_cache = {}

    @staticmethod
    def set_theme(text: str, accent: str, accent_hover: str, danger: str):
        """Renk verilmeden üretilen ikonların aktif temayı izlemesini sağlar."""
        set_glyph_theme(text, accent, accent_hover, danger)
        AuraIconFactory._icon_cache.clear()

    @staticmethod
    def tinted(icon: QIcon, color: str, size: int = 18) -> QIcon:
        """Dosya türü gibi çok renkli ikonları tek tema rengine boyar."""
        source = icon.pixmap(size * 4, size * 4)
        if source.isNull():
            return icon
        source.setDevicePixelRatio(1.0)
        result = QPixmap(source.size())
        result.fill(Qt.GlobalColor.transparent)
        p = QPainter(result)
        p.drawPixmap(0, 0, source)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(result.rect(), QColor(color))
        p.end()
        result.setDevicePixelRatio(4.0)
        return QIcon(result)

    @classmethod
    def icon_app(cls) -> QIcon:
        if cls._cached_app_icon is not None and not cls._cached_app_icon.isNull():
            return cls._cached_app_icon

        # 1. Varsayılan ICO dosyası (16, 24, 32, 48, 64, 128, 256 mipmap çözünürlükleri içerir)
        ico_path = _find_app_icon_path("app_icon.ico")
        if ico_path and os.path.exists(ico_path):
            icon = QIcon(ico_path)
            if not icon.isNull():
                cls._cached_app_icon = icon
                return icon

        # 2. PNG dosyasından çoklu ölçeklendirme
        png_path = _find_app_icon_path("app_icon.png")
        if png_path and os.path.exists(png_path):
            base_pix = QPixmap(png_path)
            if not base_pix.isNull():
                icon = QIcon()
                for size in [16, 24, 32, 48, 64, 128, 256]:
                    scaled = base_pix.scaled(
                        size, size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation
                    )
                    icon.addPixmap(scaled)
                cls._cached_app_icon = icon
                return icon

        # 3. Yedek (fallback) vektörel ikon
        icon = QIcon()
        for size in [16, 24, 32, 48, 64, 128, 256]:
            pix = QPixmap(size, size)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

            grad = QLinearGradient(0, 0, size, size)
            grad.setColorAt(0.0, QColor("#1e293b"))
            grad.setColorAt(1.0, QColor("#0f172a"))
            p.setBrush(QBrush(grad))
            p.setPen(Qt.PenStyle.NoPen)
            corner = size * 0.22
            p.drawRoundedRect(QRectF(size * 0.05, size * 0.05, size * 0.9, size * 0.9), corner, corner)
            p.end()
            icon.addPixmap(pix)

        cls._cached_app_icon = icon
        return icon

    @classmethod
    def pixmap_app(cls, size: int = 256) -> QPixmap:
        icon = cls.icon_app()
        if not icon.isNull():
            return icon.pixmap(size, size)
        return QPixmap()


    @staticmethod
    def icon_toolbox(color: str = None):
        pix, p = AuraIconFactory._base()
        col = QColor(color or AuraGlyphEngine.theme_text)
        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(3, 9, 20, 13, 3, 3)
        p.drawLine(3, 14, 23, 14)
        p.drawArc(8, 4, 10, 8, 0, 180 * 16)
        p.setBrush(QBrush(QColor(color or "#388bfd")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(7, 12.5, 3, 3.5), 1, 1)
        p.drawRoundedRect(QRectF(16, 12.5, 3, 3.5), 1, 1)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_word():
        pix, p = AuraIconFactory._base()
        p.setBrush(QBrush(QColor("#2b579a")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(4, 3, 18, 20), 2.5, 2.5)
        p.setBrush(QBrush(QColor("#185abd")))
        p.drawRoundedRect(QRectF(3, 7, 10, 12), 2, 2)
        p.setPen(QColor("#ffffff"))
        font = QFont(ui_font_family(), 8, QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(QRectF(3, 6, 10, 14), Qt.AlignmentFlag.AlignCenter, "W")
        p.setPen(QPen(QColor("#ffffff"), 1.2))
        p.drawLine(15, 8, 19, 8)
        p.drawLine(15, 12, 19, 12)
        p.drawLine(15, 16, 19, 16)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_select_rect():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#388bfd"), 1.8, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.drawRoundedRect(3, 3, 20, 20, 3, 3)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pen(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0284c7")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.MiterJoin))
        path = QPainterPath()
        path.moveTo(4, 6); path.lineTo(6, 15); path.lineTo(10, 22); path.lineTo(14, 15); path.lineTo(16, 6)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    # ... İhtiyaç duyulan tüm ikon metotları ...
    @staticmethod
    def icon_contents():
        pix, p = AuraIconFactory._base()
        p.setBrush(QColor(AuraGlyphEngine.theme_text))
        p.drawEllipse(3, 6, 2, 2); p.drawEllipse(3, 12, 2, 2); p.drawEllipse(3, 18, 2, 2)
        p.setPen(QPen(QColor(AuraGlyphEngine.theme_text), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(8, 7, 22, 7); p.drawLine(8, 13, 22, 13); p.drawLine(8, 19, 22, 19)
        p.end()
        return QIcon(pix)


    @staticmethod
    def icon_select_lasso(color=None):
        pix, p = AuraIconFactory._base()
        c = QColor(color) if color else QColor("#388bfd")
        p.setPen(QPen(c, 1.8, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        path = QPainterPath()
        path.moveTo(6, 12); path.cubicTo(6, 4, 20, 4, 20, 12); path.cubicTo(20, 20, 14, 22, 10, 18); path.lineTo(6, 22)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_select_move(color=None):
        pix, p = AuraIconFactory._base()
        c = QColor(color) if color else QColor("#388bfd")
        p.setPen(QPen(c, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Dikey çizgi ve ok uçları
        p.drawLine(13, 4, 13, 22)
        p.drawLine(10, 7, 13, 4); p.drawLine(16, 7, 13, 4)
        p.drawLine(10, 19, 13, 22); p.drawLine(16, 19, 13, 22)
        # Yatay çizgi ve ok uçları
        p.drawLine(4, 13, 22, 13)
        p.drawLine(7, 10, 4, 13); p.drawLine(7, 16, 4, 13)
        p.drawLine(19, 10, 22, 13); p.drawLine(19, 16, 22, 13)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_drag_handle(color=None, active=False):
        """
        Metin kutuları, araç çubukları ve hareketli pencereler için
        ultra modern 4 yönlü pusula + dokunsal tutamaç vektörel ikonu.
        """
        pix, p = AuraIconFactory._base()
        c = QColor(color) if color else QColor("#38bdf8" if active else "#e2e8f0")
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx, cy = 13.0, 13.0

        # Merkez bağlantı noktası
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(c))
        p.drawEllipse(QPointF(cx, cy), 1.4, 1.4)

        # 4 yönlü pusula okları
        pen = QPen(c, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLine(QPointF(cx, cy - 6.5), QPointF(cx, cy + 6.5))
        p.drawLine(QPointF(cx - 6.5, cy), QPointF(cx + 6.5, cy))

        # Ok kanatları (chevrons)
        p.drawLine(QPointF(cx, cy - 6.5), QPointF(cx - 2.5, cy - 4.0))
        p.drawLine(QPointF(cx, cy - 6.5), QPointF(cx + 2.5, cy - 4.0))
        p.drawLine(QPointF(cx, cy + 6.5), QPointF(cx - 2.5, cy + 4.0))
        p.drawLine(QPointF(cx, cy + 6.5), QPointF(cx + 2.5, cy + 4.0))
        p.drawLine(QPointF(cx - 6.5, cy), QPointF(cx - 4.0, cy - 2.5))
        p.drawLine(QPointF(cx - 6.5, cy), QPointF(cx - 4.0, cy + 2.5))
        p.drawLine(QPointF(cx + 6.5, cy), QPointF(cx + 4.0, cy - 2.5))
        p.drawLine(QPointF(cx + 6.5, cy), QPointF(cx + 4.0, cy + 2.5))

        p.end()
        return QIcon(pix)

    @classmethod
    def icon_link(cls, color="#e2e8f0") -> QIcon:
        pix, p = cls._base()
        p.save()
        p.translate(13, 13)
        p.rotate(-45)
        pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(-9, -4, 9, 8, 4, 4)
        p.drawRoundedRect(0, -4, 9, 8, 4, 4)
        p.restore()
        p.end()
        return QIcon(pix)

    @classmethod
    def icon_align_left(cls, color="#e2e8f0") -> QIcon:
        pix, p = cls._base()
        pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(5, 6), QPointF(21, 6))
        p.drawLine(QPointF(5, 11), QPointF(15, 11))
        p.drawLine(QPointF(5, 16), QPointF(21, 16))
        p.drawLine(QPointF(5, 21), QPointF(13, 21))
        p.end()
        return QIcon(pix)

    @classmethod
    def icon_align_center(cls, color="#e2e8f0") -> QIcon:
        pix, p = cls._base()
        pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(5, 6), QPointF(21, 6))
        p.drawLine(QPointF(8, 11), QPointF(18, 11))
        p.drawLine(QPointF(5, 16), QPointF(21, 16))
        p.drawLine(QPointF(9, 21), QPointF(17, 21))
        p.end()
        return QIcon(pix)

    @classmethod
    def icon_align_right(cls, color="#e2e8f0") -> QIcon:
        pix, p = cls._base()
        pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(5, 6), QPointF(21, 6))
        p.drawLine(QPointF(11, 11), QPointF(21, 11))
        p.drawLine(QPointF(5, 16), QPointF(21, 16))
        p.drawLine(QPointF(13, 21), QPointF(21, 21))
        p.end()
        return QIcon(pix)

    @classmethod
    def icon_align_justify(cls, color="#e2e8f0") -> QIcon:
        pix, p = cls._base()
        pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(5, 6), QPointF(21, 6))
        p.drawLine(QPointF(5, 11), QPointF(21, 11))
        p.drawLine(QPointF(5, 16), QPointF(21, 16))
        p.drawLine(QPointF(5, 21), QPointF(21, 21))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_select_pan(color=None):
        pix, p = AuraIconFactory._base()
        c = QColor(color) if color else QColor("#388bfd")
        p.setPen(QPen(c, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        fill_c = QColor(c)
        fill_c.setAlpha(40)
        p.setBrush(QBrush(fill_c))
        path = QPainterPath()
        path.moveTo(8, 14)
        path.lineTo(8, 8)
        path.quadTo(9, 6, 10, 8)
        path.lineTo(10, 13)
        path.lineTo(10, 5)
        path.quadTo(11.5, 3.5, 13, 5)
        path.lineTo(13, 13)
        path.lineTo(13, 6)
        path.quadTo(14.5, 4.5, 16, 6)
        path.lineTo(16, 13)
        path.lineTo(16, 8)
        path.quadTo(17.5, 6.5, 19, 8)
        path.lineTo(19, 16)
        path.quadTo(19, 22, 13, 22)
        path.quadTo(8, 22, 8, 17)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)


    @staticmethod
    def icon_highlighter(color: str = None):
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ffd600")
        p.setPen(QPen(QColor("#ffffff"), 1.2))
        p.setBrush(QBrush(QColor("#ffffff")))
        p.drawPolygon(QPolygonF([QPointF(4, 9), QPointF(17, 9), QPointF(14, 15), QPointF(7, 15)]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawPolygon(QPolygonF([QPointF(7, 16), QPointF(14, 16), QPointF(12, 22), QPointF(6, 20)]))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_text_box():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor(AuraGlyphEngine.theme_text), 1.4))
        p.drawRoundedRect(3, 3, 20, 20, 4, 4)
        p.drawLine(8, 8, 18, 8); p.drawLine(13, 8, 13, 18)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_eraser(color: str = None) -> QIcon:
        """Gerçekçi silgi ikonu (Eğik gövdeli, kılıflı, silgi ucu ve silme izli)"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")

        # 1. Taban silgi ucu (sol alt, yumuşak pembe/saydam gölge)
        rubber_path = QPainterPath()
        rubber_path.moveTo(3.2, 14.8)
        rubber_path.lineTo(8.2, 19.8)
        rubber_path.lineTo(13.2, 14.8)
        rubber_path.lineTo(8.2, 9.8)
        rubber_path.closeSubpath()

        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 75)))
        p.drawPath(rubber_path)

        # 2. Silgi kılıfı/ambalajı (sağ üst, yuvarlatılmış arka uç)
        sleeve_path = QPainterPath()
        sleeve_path.moveTo(8.2, 9.8)
        sleeve_path.lineTo(13.2, 14.8)
        sleeve_path.lineTo(19.2, 8.8)
        sleeve_path.quadTo(20.4, 7.6, 19.2, 6.4)
        sleeve_path.lineTo(16.0, 3.2)
        sleeve_path.quadTo(14.8, 2.0, 13.6, 3.2)
        sleeve_path.lineTo(8.2, 9.8)
        sleeve_path.closeSubpath()

        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(col))
        p.drawPath(sleeve_path)

        # 3. Kılıf kenar şeridi / kuşak çizgisi
        p.setPen(QPen(QColor(255, 255, 255, 220), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(9.5, 8.5), QPointF(14.5, 13.5))

        # 4. Alt yüzey silme hareket çizgileri / toz izi
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(2.0, 21.0), QPointF(11.0, 21.0))
        p.drawLine(QPointF(14.0, 21.0), QPointF(18.5, 21.0))

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_skip_back(color: str = None) -> QIcon:
        """Medyada Geri Atlama (<<) İkonu - Dolgulu Çift Üçgen"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p1 = QPainterPath()
        p1.moveTo(11.5, 6.0)
        p1.lineTo(4.5, 12.0)
        p1.lineTo(11.5, 18.0)
        p1.closeSubpath()
        p.drawPath(p1)

        p2 = QPainterPath()
        p2.moveTo(19.0, 6.0)
        p2.lineTo(12.0, 12.0)
        p2.lineTo(19.0, 18.0)
        p2.closeSubpath()
        p.drawPath(p2)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_skip_forward(color: str = None) -> QIcon:
        """Medyada İleri Atlama (>>) İkonu - Dolgulu Çift Üçgen"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p1 = QPainterPath()
        p1.moveTo(5.0, 6.0)
        p1.lineTo(12.0, 12.0)
        p1.lineTo(5.0, 18.0)
        p1.closeSubpath()
        p.drawPath(p1)

        p2 = QPainterPath()
        p2.moveTo(12.5, 6.0)
        p2.lineTo(19.5, 12.0)
        p2.lineTo(12.5, 18.0)
        p2.closeSubpath()
        p.drawPath(p2)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_media_prev(color: str = None) -> QIcon:
        """Medyada Önceki Parça / Cümle (|◀) İkonu - Kesinlikle 'K' şeklinde değil, profesyonel medya ikonu"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        # Sol dikey çubuk (bar)
        p.drawRoundedRect(QRectF(4.5, 6.0, 2.5, 12.0), 1.0, 1.0)
        # Sola bakan dolgulu üçgen
        path = QPainterPath()
        path.moveTo(18.5, 6.0)
        path.lineTo(9.0, 12.0)
        path.lineTo(18.5, 18.0)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_media_next(color: str = None) -> QIcon:
        """Medyada Sonraki Parça / Cümle (▶|) İkonu - Dolgulu medya ikonu"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        # Sağa bakan dolgulu üçgen
        path = QPainterPath()
        path.moveTo(5.5, 6.0)
        path.lineTo(15.0, 12.0)
        path.lineTo(5.5, 18.0)
        path.closeSubpath()
        p.drawPath(path)
        # Sağ dikey çubuk (bar)
        p.drawRoundedRect(QRectF(17.0, 6.0, 2.5, 12.0), 1.0, 1.0)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_speed(color: str = None) -> QIcon:
        """Okuma Hızı / Hız Göstergesi İkonu"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(3.5, 4.0, 17.0, 17.0), 30 * 16, 200 * 16)
        # Gösterge ibresi
        p.drawLine(QPointF(12.0, 14.5), QPointF(16.5, 9.0))
        p.setBrush(QBrush(col))
        p.drawEllipse(QPointF(12.0, 14.5), 2.0, 2.0)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_paste(color: str = None) -> QIcon:
        """Panodan Yapıştır İkonu"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4.0, 5.0, 14.0, 16.0), 2.0, 2.0)
        # Klips
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(8.0, 2.5, 6.0, 3.5), 1.0, 1.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        # İç çizgiler
        p.drawLine(QPointF(7.0, 10.0), QPointF(15.0, 10.0))
        p.drawLine(QPointF(7.0, 14.0), QPointF(15.0, 14.0))
        p.drawLine(QPointF(7.0, 18.0), QPointF(12.0, 18.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_export_audio(color: str = None) -> QIcon:
        """Ses Dosyasını Kaydet / Dışa Aktar İkonu"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Hoparlör / Ses simgesi
        speaker = QPainterPath()
        speaker.moveTo(3.5, 9.0)
        speaker.lineTo(6.5, 9.0)
        speaker.lineTo(10.5, 5.5)
        speaker.lineTo(10.5, 18.5)
        speaker.lineTo(6.5, 15.0)
        speaker.lineTo(3.5, 15.0)
        speaker.closeSubpath()
        p.drawPath(speaker)
        # İndirme oku
        p.drawLine(QPointF(17.0, 6.0), QPointF(17.0, 17.0))
        p.drawLine(QPointF(14.0, 14.0), QPointF(17.0, 17.0))
        p.drawLine(QPointF(20.0, 14.0), QPointF(17.0, 17.0))
        p.drawLine(QPointF(13.0, 20.0), QPointF(21.0, 20.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_undo():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor(AuraGlyphEngine.theme_text), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(7, 8, 14, 14, 0, 150 * 16)
        p.setBrush(QBrush(QColor(AuraGlyphEngine.theme_text)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(7, 4), QPointF(3, 9), QPointF(9, 12)]))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_redo():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor(AuraGlyphEngine.theme_text), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(5, 8, 14, 14, 30 * 16, 150 * 16)
        p.setBrush(QBrush(QColor(AuraGlyphEngine.theme_text)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(19, 4), QPointF(23, 9), QPointF(17, 12)]))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_rotate(color=None):
        """Sağa Döndür (Sayfa Silüeti ve Saat Yönünde Dönüş Oku - CW 90°)"""
        pix, p = AuraIconFactory._base()
        col = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        # 1. Dikey sayfa silüeti (ortalanmış, yuvarlatılmış köşeli belge)
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(7.5, 9.0, 11.0, 13.5), 1.5, 1.5)
        # Sayfa içi ipucu satırları
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 150), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(10.5, 13.5), QPointF(15.5, 13.5))
        p.drawLine(QPointF(10.5, 17.0), QPointF(14.5, 17.0))
        # 2. Sağa dönen kavisli rotasyon yayı
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        arc_path = QPainterPath()
        arc_path.moveTo(7.5, 9.5)
        arc_path.cubicTo(7.5, 3.5, 16.5, 3.0, 21.0, 7.0)
        p.drawPath(arc_path)
        # 3. Sağa/aşağı dönüş yönlü ok ucu
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawPolygon(QPolygonF([QPointF(23.0, 5.0), QPointF(18.5, 5.0), QPointF(21.0, 9.5)]))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_rotate_ccw(color=None):
        """Sola Döndür (Sayfa Silüeti ve Saat Yönünün Tersinde Dönüş Oku - CCW 90°)"""
        pix, p = AuraIconFactory._base()
        col = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        # 1. Dikey sayfa silüeti (ortalanmış, yuvarlatılmış köşeli belge)
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(7.5, 9.0, 11.0, 13.5), 1.5, 1.5)
        # Sayfa içi ipucu satırları
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 150), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(10.5, 13.5), QPointF(15.5, 13.5))
        p.drawLine(QPointF(10.5, 17.0), QPointF(14.5, 17.0))
        # 2. Sola dönen kavisli rotasyon yayı
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        arc_path = QPainterPath()
        arc_path.moveTo(18.5, 9.5)
        arc_path.cubicTo(18.5, 3.5, 9.5, 3.0, 5.0, 7.0)
        p.drawPath(arc_path)
        # 3. Sola/aşağı dönüş yönlü ok ucu
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawPolygon(QPolygonF([QPointF(3.0, 5.0), QPointF(7.5, 5.0), QPointF(5.0, 9.5)]))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_print(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ffffff")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(8.0, 4.5, 10.0, 5.0), 1.5, 1.5)
        p.drawRoundedRect(QRectF(4.5, 9.5, 17.0, 7.5), 2.5, 2.5)
        paper = QPainterPath()
        paper.moveTo(8.0, 14.0)
        paper.lineTo(8.0, 20.5)
        paper.lineTo(18.0, 20.5)
        paper.lineTo(18.0, 14.0)
        p.drawPath(paper)
        p.drawLine(QPointF(10.5, 17.5), QPointF(15.5, 17.5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_save():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor(AuraGlyphEngine.theme_text), 1.4))
        p.drawRoundedRect(4, 4, 18, 18, 2, 2)
        p.drawRect(7, 4, 12, 6); p.drawRect(7, 14, 12, 8)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pointer():
        pix, p = AuraIconFactory._base()
        # Laser wand shaft
        p.setPen(QPen(QColor(AuraGlyphEngine.theme_text), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(5, 21), QPointF(13, 13))
        # Red tip
        p.setPen(QPen(QColor("#ff5252"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(13, 13), QPointF(16, 10))
        # Glowing dot
        p.setBrush(QBrush(QColor("#ff1744")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(17, 4, 7, 7))
        # Laser sparks
        p.setPen(QPen(QColor("#ff5252"), 1.2))
        p.drawLine(QPointF(20.5, 1), QPointF(20.5, 3))
        p.drawLine(QPointF(20.5, 12), QPointF(20.5, 14))
        p.drawLine(QPointF(14, 7.5), QPointF(16, 7.5))
        p.drawLine(QPointF(25, 7.5), QPointF(27, 7.5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_cursor():
        pix, p = AuraIconFactory._base()
        path = QPainterPath()
        path.moveTo(5.5, 4.0)
        path.lineTo(5.5, 20.0)
        path.lineTo(10.2, 15.8)
        path.lineTo(14.0, 23.0)
        path.lineTo(17.0, 21.4)
        path.lineTo(13.2, 14.4)
        path.lineTo(19.0, 14.4)
        path.closeSubpath()
        p.setBrush(QBrush(QColor(AuraGlyphEngine.theme_text)))
        p.setPen(QPen(QColor("#1e1e1e"), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_search(color: str = None):
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ffffff")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QRectF(4.0, 4.0, 11.5, 11.5))
        p.drawLine(QPointF(12.5, 12.5), QPointF(20.0, 20.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_reorder():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#58a6ff"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        # 3 horizontal page lines
        p.drawLine(3, 7, 15, 7)
        p.drawLine(3, 13, 15, 13)
        p.drawLine(3, 19, 15, 19)
        # Up arrow
        p.drawLine(20, 5, 20, 11)
        p.drawLine(17, 8, 20, 5); p.drawLine(23, 8, 20, 5)
        # Down arrow
        p.drawLine(20, 15, 20, 21)
        p.drawLine(17, 18, 20, 21); p.drawLine(23, 18, 20, 21)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_organize(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#22c55e")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(5.0, 5.0, 6.5, 6.5), 1.8, 1.8)
        p.drawRoundedRect(QRectF(14.5, 5.0, 6.5, 6.5), 1.8, 1.8)
        p.drawRoundedRect(QRectF(5.0, 14.5, 6.5, 6.5), 1.8, 1.8)
        p.drawRoundedRect(QRectF(14.5, 14.5, 6.5, 6.5), 1.8, 1.8)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_page_number():
        pix, p = AuraIconFactory._base()
        # Page sheet outline & background
        p.setPen(QPen(QColor("#58a6ff"), 1.4))
        p.setBrush(QBrush(QColor("#1e293b")))
        p.drawRoundedRect(QRectF(4.0, 3.0, 18.0, 20.0), 2.0, 2.0)

        # Subtle text lines on upper page
        p.setPen(QPen(QColor("#64748b"), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 7.5), QPointF(19.0, 7.5))
        p.drawLine(QPointF(7.0, 11.0), QPointF(16.0, 11.0))

        # Bottom number badge / pill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#388bfd")))
        p.drawRoundedRect(QRectF(7.5, 14.5, 11.0, 7.0), 2.0, 2.0)

        # "1" symbol
        p.setPen(QPen(QColor("#ffffff")))
        p.setFont(QFont(ui_font_family(), 6, QFont.Weight.Bold))
        p.drawText(QRectF(7.5, 14.0, 11.0, 7.5), Qt.AlignmentFlag.AlignCenter, "1")

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_lock(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#3b82f6")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        shield = QPainterPath()
        shield.moveTo(13.0, 5.0)
        shield.lineTo(19.5, 6.5)
        shield.quadTo(20.0, 13.0, 13.0, 21.5)
        shield.quadTo(6.0, 13.0, 6.5, 6.5)
        shield.closeSubpath()
        p.drawPath(shield)
        chk = QPainterPath()
        chk.moveTo(9.5, 13.0)
        chk.lineTo(12.0, 15.5)
        chk.lineTo(16.5, 10.5)
        p.drawPath(chk)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_watermark():
        pix, p = AuraIconFactory._base()
        # Page background outline
        p.setPen(QPen(QColor('#707070'), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(QBrush(QColor('#2a2a2a')))
        p.drawRoundedRect(QRectF(4.0, 3.5, 14.0, 19.0), 2.0, 2.0)
        
        # Diagonal watermark stamp
        p.save()
        p.translate(13.0, 13.0)
        p.rotate(-35)
        # Stamp outline
        p.setPen(QPen(QColor('#00e5ff'), 1.3, Qt.PenStyle.DashLine))
        p.setBrush(QBrush(QColor(0, 229, 255, 45)))
        p.drawRoundedRect(QRectF(-8.0, -4.0, 16.0, 8.0), 1.5, 1.5)
        
        # Stamp letter / symbol
        p.setFont(QFont("Arial", 5, QFont.Weight.Bold))
        p.setPen(QPen(QColor('#00e5ff')))
        p.drawText(QRectF(-8.0, -4.0, 16.0, 8.0), Qt.AlignmentFlag.AlignCenter, "W")
        p.restore()

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_background():
        pix, p = AuraIconFactory._base()
        # Back layer (colored background sheet)
        p.setPen(QPen(QColor('#388bfd'), 1.2))
        p.setBrush(QBrush(QColor('#1f3a5f')))
        p.drawRoundedRect(QRectF(8.0, 3.5, 14.0, 15.0), 2.0, 2.0)

        # Front layer (content sheet with transparent window)
        p.setPen(QPen(QColor('#ffffff'), 1.4))
        p.setBrush(QBrush(QColor('#252525')))
        p.drawRoundedRect(QRectF(4.0, 7.5, 14.0, 15.0), 2.0, 2.0)

        p.setPen(QPen(QColor('#888888'), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 12.0), QPointF(14.0, 12.0))
        p.drawLine(QPointF(7.0, 15.0), QPointF(15.0, 15.0))
        p.drawLine(QPointF(7.0, 18.0), QPointF(11.0, 18.0))

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_recovery():
        pix, p = AuraIconFactory._base()
        # Key head (circle with hole)
        p.setPen(QPen(QColor('#10b981'), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(QBrush(QColor('#064e3b')))
        p.drawEllipse(QRectF(4.0, 5.0, 9.0, 9.0))
        p.drawEllipse(QRectF(7.0, 8.0, 3.0, 3.0))

        # Key shaft and bits
        p.setPen(QPen(QColor('#10b981'), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(11.5, 12.5), QPointF(20.5, 21.5))
        # Teeth
        p.drawLine(QPointF(17.5, 18.5), QPointF(20.5, 15.5))
        p.drawLine(QPointF(19.5, 20.5), QPointF(21.5, 18.5))

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_merge():
        pix, p = AuraIconFactory._base()
        # Left sheet
        p.setPen(QPen(QColor('#388bfd'), 1.3))
        p.setBrush(QBrush(QColor('#1a2736')))
        p.drawRoundedRect(QRectF(3.0, 4.0, 11.0, 15.0), 1.5, 1.5)
        
        # Right sheet
        p.setPen(QPen(QColor('#58a6ff'), 1.3))
        p.setBrush(QBrush(QColor('#21344d')))
        p.drawRoundedRect(QRectF(11.0, 7.0, 11.0, 15.0), 1.5, 1.5)

        # Merge plus
        p.setPen(QPen(QColor('#ffffff'), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(6.0, 11.5), QPointF(10.0, 11.5))
        p.drawLine(QPointF(8.0, 9.5), QPointF(8.0, 13.5))

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_split():
        pix, p = AuraIconFactory._base()
        # Left half sheet
        p.setPen(QPen(QColor('#f85149'), 1.3))
        p.setBrush(QBrush(QColor('#2e1919')))
        p.drawRoundedRect(QRectF(3.0, 4.0, 8.5, 18.0), 1.5, 1.5)

        # Right half sheet
        p.setPen(QPen(QColor('#f85149'), 1.3))
        p.setBrush(QBrush(QColor('#2e1919')))
        p.drawRoundedRect(QRectF(14.5, 4.0, 8.5, 18.0), 1.5, 1.5)

        # Scissor / split mark in center
        p.setPen(QPen(QColor('#ffffff'), 1.4, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(13.0, 5.0), QPointF(13.0, 21.0))

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_epub():
        pix, p = AuraIconFactory._base()
        # Open book pages
        p.setPen(QPen(QColor('#f59e0b'), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor('#2b2210')))
        
        path = QPainterPath()
        path.moveTo(13.0, 19.0)
        path.lineTo(4.0, 17.0)
        path.lineTo(4.0, 6.0)
        path.quadTo(8.5, 7.5, 13.0, 6.0)
        path.quadTo(17.5, 7.5, 22.0, 6.0)
        path.lineTo(22.0, 17.0)
        path.lineTo(13.0, 19.0)
        p.drawPath(path)

        # Book spine center line
        p.setPen(QPen(QColor('#f59e0b'), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(13.0, 6.0), QPointF(13.0, 19.0))

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_mobi():
        pix, p = AuraIconFactory._base()
        # E-Reader / Mobile device frame
        p.setPen(QPen(QColor('#a855f7'), 1.4))
        p.setBrush(QBrush(QColor('#1e142e')))
        p.drawRoundedRect(QRectF(5.0, 3.0, 16.0, 20.0), 2.5, 2.5)

        # Screen area
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor('#33224d')))
        p.drawRoundedRect(QRectF(7.0, 5.5, 12.0, 13.5), 1.0, 1.0)

        # Reading lines
        p.setPen(QPen(QColor('#c084fc'), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(9.0, 8.5), QPointF(16.0, 8.5))
        p.drawLine(QPointF(9.0, 11.5), QPointF(17.0, 11.5))
        p.drawLine(QPointF(9.0, 14.5), QPointF(14.0, 14.5))

        # Bottom home dot
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor('#a855f7')))
        p.drawEllipse(QRectF(12.0, 20.2, 2.0, 2.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_powerpoint():
        pix, p = AuraIconFactory._base()
        p.setBrush(QBrush(QColor("#a2361d")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(4, 3, 18, 20), 2.5, 2.5)
        p.setBrush(QBrush(QColor("#d24726")))
        p.drawRoundedRect(QRectF(3, 7, 10, 12), 2, 2)
        p.setPen(QColor("#ffffff"))
        font = QFont(ui_font_family(), 8, QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(QRectF(3, 6, 10, 14), Qt.AlignmentFlag.AlignCenter, "P")
        p.setPen(QPen(QColor("#ffffff"), 1.2))
        p.drawArc(14, 8, 6, 6, 0, 270 * 16)
        p.drawLine(14, 17, 19, 17)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_excel():
        pix, p = AuraIconFactory._base()
        p.setBrush(QBrush(QColor("#0e5a2f")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(4, 3, 18, 20), 2.5, 2.5)
        p.setBrush(QBrush(QColor("#107c41")))
        p.drawRoundedRect(QRectF(3, 7, 10, 12), 2, 2)
        p.setPen(QColor("#ffffff"))
        font = QFont(ui_font_family(), 8, QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(QRectF(3, 6, 10, 14), Qt.AlignmentFlag.AlignCenter, "X")
        p.setPen(QPen(QColor("#ffffff"), 1.0))
        p.drawRect(14, 7, 6, 10)
        p.drawLine(17, 7, 17, 17)
        p.drawLine(14, 12, 20, 12)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_view_single(color: str = None):
        pix, p = AuraIconFactory._base()
        c_acc = QColor(color or "#38bdf8")
        p.setPen(QPen(c_acc, 1.5))
        p.setBrush(QBrush(QColor(c_acc.red(), c_acc.green(), c_acc.blue(), 30)))
        p.drawRoundedRect(QRectF(7, 3, 12, 20), 2, 2)
        p.setPen(QPen(QColor("#94a3b8"), 1.0))
        p.drawLine(10, 8, 16, 8)
        p.drawLine(10, 12, 16, 12)
        p.drawLine(10, 16, 14, 16)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_view_double(color: str = None):
        pix, p = AuraIconFactory._base()
        c_acc = QColor(color or "#38bdf8")
        p.setPen(QPen(c_acc, 1.2))
        p.setBrush(QBrush(QColor(c_acc.red(), c_acc.green(), c_acc.blue(), 30)))
        p.drawRoundedRect(QRectF(2, 4, 10, 18), 1.5, 1.5)
        p.drawRoundedRect(QRectF(14, 4, 10, 18), 1.5, 1.5)
        p.setPen(QPen(QColor("#94a3b8"), 0.9))
        p.drawLine(4, 8, 9, 8)
        p.drawLine(4, 12, 9, 12)
        p.drawLine(16, 8, 21, 8)
        p.drawLine(16, 12, 21, 12)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_multiview(color: str = None):
        pix, p = AuraIconFactory._base()
        c_acc = QColor(color or "#38bdf8")
        p.setPen(QPen(c_acc, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(c_acc.red(), c_acc.green(), c_acc.blue(), 25)))
        p.drawRoundedRect(QRectF(2.5, 3.5, 9.5, 19.0), 2.0, 2.0)
        p.drawRoundedRect(QRectF(14.0, 3.5, 9.5, 19.0), 2.0, 2.0)
        p.setPen(QPen(QColor(color or "#94a3b8"), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(5.0, 8.0), QPointF(9.5, 8.0))
        p.drawLine(QPointF(5.0, 12.0), QPointF(9.5, 12.0))
        p.drawLine(QPointF(5.0, 16.0), QPointF(8.0, 16.0))
        p.drawLine(QPointF(16.5, 8.0), QPointF(21.0, 8.0))
        p.drawLine(QPointF(16.5, 12.0), QPointF(21.0, 12.0))
        p.drawLine(QPointF(16.5, 16.0), QPointF(19.5, 16.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_swap(color: str = None):
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#94a3b8")
        pen = QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(4.0, 9.0), QPointF(20.0, 9.0))
        path_right = QPainterPath()
        path_right.moveTo(16.0, 5.5)
        path_right.lineTo(20.5, 9.0)
        path_right.lineTo(16.0, 12.5)
        p.drawPath(path_right)
        p.drawLine(QPointF(22.0, 17.0), QPointF(6.0, 17.0))
        path_left = QPainterPath()
        path_left.moveTo(10.0, 13.5)
        path_left.lineTo(5.5, 17.0)
        path_left.lineTo(10.0, 20.5)
        p.drawPath(path_left)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_new_document(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        doc = QPainterPath()
        doc.moveTo(11.5, 21.0)
        doc.lineTo(6.5, 21.0)
        doc.lineTo(6.5, 5.0)
        doc.lineTo(14.0, 5.0)
        doc.lineTo(19.5, 10.5)
        doc.lineTo(19.5, 12.0)
        p.drawPath(doc)
        fold = QPainterPath()
        fold.moveTo(14.0, 5.0)
        fold.lineTo(14.0, 10.5)
        fold.lineTo(19.5, 10.5)
        p.drawPath(fold)
        p.drawLine(QPointF(14.0, 17.5), QPointF(20.0, 17.5))
        p.drawLine(QPointF(17.0, 14.5), QPointF(17.0, 20.5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_add_page():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#a855f7"), 1.4))
        p.setBrush(QBrush(QColor(168, 85, 247, 25)))
        p.drawRoundedRect(QRectF(4, 3, 14, 19), 2, 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#10b981")))
        p.drawEllipse(QRectF(15, 14, 9, 9))
        p.setPen(QPen(QColor("#ffffff"), 1.4))
        p.drawLine(19, 16, 19, 21)
        p.drawLine(17, 18, 21, 18)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_settings(color: str = None):
        pix, p = AuraIconFactory._base()
        col = QColor(color or AuraGlyphEngine.theme_text)
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(13, 13), 3.0, 3.0)
        for i in range(8):
            angle = i * (2 * math.pi / 8)
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            p.drawLine(QPointF(13 + cos_a * 5.8, 13 + sin_a * 5.8),
                       QPointF(13 + cos_a * 8.8, 13 + sin_a * 8.8))
        p.drawEllipse(QPointF(13, 13), 5.8, 5.8)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_update():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#38bdf8"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(4, 4, 18, 18, 45 * 16, 260 * 16)
        p.drawLine(15, 4, 18, 7)
        p.drawLine(15, 10, 18, 7)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_solid_stop(color: str = None) -> QIcon:
        """14 px gibi çok küçük boyutlarda da okunan dolgulu durdur ikonu."""
        pix, p = AuraIconFactory._base()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color or "#ef4444"))
        p.drawRoundedRect(QRectF(5.5, 5.5, 15.0, 15.0), 3.0, 3.0)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_solid_pause(color: str = None) -> QIcon:
        """14 px gibi çok küçük boyutlarda da okunan dolgulu duraklat ikonu."""
        pix, p = AuraIconFactory._base()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color or "#f1f5f9"))
        p.drawRoundedRect(QRectF(6.5, 5.0, 4.6, 16.0), 1.6, 1.6)
        p.drawRoundedRect(QRectF(14.9, 5.0, 4.6, 16.0), 1.6, 1.6)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_collapse_window(color: str = None):
        """Pencereyi kompakt kapsüle küçültme ikonu: dört köşe içe doğru bakar."""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a8b2c1")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x, y, dx, dy in ((11, 11, -1, -1), (15, 11, 1, -1), (15, 15, 1, 1), (11, 15, -1, 1)):
            p.drawLine(QPointF(x, y), QPointF(x + 5 * dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + 5 * dy))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_fullscreen(color: str = None):
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a8b2c1")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Top Left
        p.drawLine(QPointF(6, 11), QPointF(6, 6))
        p.drawLine(QPointF(6, 6), QPointF(11, 6))
        # Top Right
        p.drawLine(QPointF(15, 6), QPointF(20, 6))
        p.drawLine(QPointF(20, 6), QPointF(20, 11))
        # Bottom Right
        p.drawLine(QPointF(20, 15), QPointF(20, 20))
        p.drawLine(QPointF(20, 20), QPointF(15, 20))
        # Bottom Left
        p.drawLine(QPointF(11, 20), QPointF(6, 20))
        p.drawLine(QPointF(6, 20), QPointF(6, 15))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_sign():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#707070"), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(QBrush(QColor("#242424")))
        p.drawRoundedRect(QRectF(4.0, 3.0, 13.0, 18.0), 2.0, 2.0)

        p.setPen(QPen(QColor("#388bfd"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(6.0, 16.5)
        path.cubicTo(8.0, 13.5, 10.0, 18.5, 12.0, 14.0)
        path.cubicTo(13.5, 17.5, 15.0, 14.5, 16.5, 16.0)
        p.drawPath(path)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#f59e0b")))
        nib = QPolygonF([QPointF(17.0, 11.0), QPointF(22.0, 6.0), QPointF(23.5, 7.5), QPointF(18.5, 12.5)])
        p.drawPolygon(nib)
        p.setBrush(QBrush(QColor("#ffffff")))
        tip = QPolygonF([QPointF(15.5, 14.0), QPointF(17.0, 11.0), QPointF(18.5, 12.5)])
        p.drawPolygon(tip)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_image():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#a0aec0"), 1.4))
        p.setBrush(QBrush(QColor("#1e293b")))
        p.drawRoundedRect(QRectF(3.5, 4.5, 19.0, 15.0), 2.5, 2.5)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#f59e0b")))
        p.drawEllipse(QRectF(7.0, 7.5, 4.0, 4.0))

        p.setBrush(QBrush(QColor("#388bfd")))
        poly = QPolygonF([QPointF(4.5, 18.0), QPointF(11.0, 11.5), QPointF(16.0, 16.0), QPointF(19.0, 13.0), QPointF(21.5, 18.0)])
        p.drawPolygon(poly)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_compare(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(13.0, 5.0), QPointF(13.0, 20.5))
        p.drawLine(QPointF(9.5, 20.5), QPointF(16.5, 20.5))
        p.drawLine(QPointF(6.5, 7.5), QPointF(19.5, 7.5))
        p.drawEllipse(QRectF(12.0, 4.0, 2.0, 2.0))
        p.drawLine(QPointF(6.5, 7.5), QPointF(4.5, 13.5))
        p.drawLine(QPointF(6.5, 7.5), QPointF(8.5, 13.5))
        pan_l = QPainterPath()
        pan_l.moveTo(4.0, 13.5)
        pan_l.quadTo(6.5, 16.0, 9.0, 13.5)
        pan_l.closeSubpath()
        p.drawPath(pan_l)
        p.drawLine(QPointF(19.5, 7.5), QPointF(17.5, 13.5))
        p.drawLine(QPointF(19.5, 7.5), QPointF(21.5, 13.5))
        pan_r = QPainterPath()
        pan_r.moveTo(17.0, 13.5)
        pan_r.quadTo(19.5, 16.0, 22.0, 13.5)
        pan_r.closeSubpath()
        p.drawPath(pan_r)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_redact(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4.5, 8.5, 17.0, 9.0), 2.5, 2.5)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_ocr(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        tl = QPainterPath()
        tl.moveTo(5.0, 9.5); tl.lineTo(5.0, 7.0); tl.arcTo(5.0, 5.0, 4.0, 4.0, 180, -90); tl.lineTo(9.5, 5.0)
        p.drawPath(tl)
        tr = QPainterPath()
        tr.moveTo(16.5, 5.0); tr.lineTo(19.0, 5.0); tr.arcTo(17.0, 5.0, 4.0, 4.0, 90, -90); tr.lineTo(21.0, 9.5)
        p.drawPath(tr)
        bl = QPainterPath()
        bl.moveTo(5.0, 16.5); bl.lineTo(5.0, 19.0); bl.arcTo(5.0, 17.0, 4.0, 4.0, 180, 90); bl.lineTo(9.5, 21.0)
        p.drawPath(bl)
        br = QPainterPath()
        br.moveTo(16.5, 21.0); br.lineTo(19.0, 21.0); br.arcTo(17.0, 17.0, 4.0, 4.0, 270, 90); br.lineTo(21.0, 16.5)
        p.drawPath(br)
        p.drawLine(QPointF(10.0, 13.0), QPointF(16.0, 13.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_edit_content(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ec4899")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        doc = QPainterPath()
        doc.moveTo(11.5, 21.0)
        doc.lineTo(6.5, 21.0)
        doc.lineTo(6.5, 5.0)
        doc.lineTo(14.0, 5.0)
        doc.lineTo(19.5, 10.5)
        doc.lineTo(19.5, 12.0)
        p.drawPath(doc)
        fold = QPainterPath()
        fold.moveTo(14.0, 5.0)
        fold.lineTo(14.0, 10.5)
        fold.lineTo(19.5, 10.5)
        p.drawPath(fold)
        p.save()
        p.translate(16.5, 17.0)
        p.rotate(45)
        pencil = QPainterPath()
        pencil.moveTo(-1.6, 2.0)
        pencil.lineTo(0.0, 4.5)
        pencil.lineTo(1.6, 2.0)
        pencil.lineTo(1.6, -3.5)
        pencil.lineTo(-1.6, -3.5)
        pencil.closeSubpath()
        p.drawPath(pencil)
        p.drawLine(QPointF(-1.6, 2.0), QPointF(1.6, 2.0))
        p.restore()
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_ruler(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ec4899")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.save()
        p.translate(13.0, 13.0)
        p.rotate(-45)
        p.drawRoundedRect(QRectF(-3.0, -9.0, 6.0, 18.0), 1.8, 1.8)
        p.drawLine(QPointF(-3.0, -5.5), QPointF(-0.5, -5.5))
        p.drawLine(QPointF(-3.0, -2.0), QPointF(-1.2, -2.0))
        p.drawLine(QPointF(-3.0, 1.5), QPointF(-0.5, 1.5))
        p.drawLine(QPointF(-3.0, 5.0), QPointF(-1.2, 5.0))
        p.restore()
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_thumbnails():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#94a3b8"), 1.2))
        p.setBrush(QBrush(QColor(148, 163, 184, 45)))
        p.drawRoundedRect(QRectF(4.0, 4.0, 7.5, 7.5), 1.5, 1.5)
        p.drawRoundedRect(QRectF(14.5, 4.0, 7.5, 7.5), 1.5, 1.5)
        p.drawRoundedRect(QRectF(4.0, 14.5, 7.5, 7.5), 1.5, 1.5)
        p.drawRoundedRect(QRectF(14.5, 14.5, 7.5, 7.5), 1.5, 1.5)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_bookmark():
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#38bdf8"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(56, 189, 248, 55)))
        path = QPainterPath()
        path.moveTo(6.5, 3.5)
        path.lineTo(19.5, 3.5)
        path.lineTo(19.5, 22.5)
        path.lineTo(13.0, 17.5)
        path.lineTo(6.5, 22.5)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_trash(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or '#ef4444')
        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(6.0, 8.0), QPointF(20.0, 8.0))
        p.drawLine(QPointF(10.5, 8.0), QPointF(10.5, 6.0))
        p.drawLine(QPointF(10.5, 6.0), QPointF(15.5, 6.0))
        p.drawLine(QPointF(15.5, 6.0), QPointF(15.5, 8.0))
        body = QPainterPath()
        body.moveTo(7.5, 8.0)
        body.lineTo(8.5, 20.5)
        body.lineTo(17.5, 20.5)
        body.lineTo(18.5, 8.0)
        p.drawPath(body)
        p.drawLine(QPointF(11.0, 11.0), QPointF(11.0, 17.5))
        p.drawLine(QPointF(15.0, 11.0), QPointF(15.0, 17.5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_close(color: str = None, hover_color: str = "#ef4444") -> QIcon:
        if not color:
            try:
                from PyQt6.QtCore import QSettings
                th = QSettings("AuraPDF", "PDFViewer").value("app_theme", "gray")
                color = "#334155" if th == "light" else "#e2e8f0"
            except Exception:
                color = "#cbd5e1"

        icon = QIcon()
        col = QColor(color)
        hcol = QColor(hover_color or "#ef4444")

        # Çoklu çözünürlüklü vektörel mipmap (High-DPI ve retina ekranlarda daima kristal netliğinde)
        for sz in (12, 14, 16, 20, 24, 32, 48, 64):
            pen_w = max(1.6, sz * 0.092)
            inset = sz * 0.22

            # Normal Durum
            pix_normal = QPixmap(sz, sz)
            pix_normal.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix_normal)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(col, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(inset, inset), QPointF(sz - inset, sz - inset))
            p.drawLine(QPointF(sz - inset, inset), QPointF(inset, sz - inset))
            p.end()
            icon.addPixmap(pix_normal, QIcon.Mode.Normal, QIcon.State.Off)

            # Aktif / Üzerine Gelme (Hover) Durumu
            pix_active = QPixmap(sz, sz)
            pix_active.fill(Qt.GlobalColor.transparent)
            p2 = QPainter(pix_active)
            p2.setRenderHint(QPainter.RenderHint.Antialiasing)
            p2.setPen(QPen(hcol, pen_w * 1.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p2.drawLine(QPointF(inset, inset), QPointF(sz - inset, sz - inset))
            p2.drawLine(QPointF(sz - inset, inset), QPointF(inset, sz - inset))
            p2.end()
            icon.addPixmap(pix_active, QIcon.Mode.Active, QIcon.State.Off)

        return icon

    @staticmethod
    def icon_minus(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#cbd5e1")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 13.0), QPointF(19.0, 13.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_plus(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#cbd5e1")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 13.0), QPointF(19.0, 13.0))
        p.drawLine(QPointF(13.0, 7.0), QPointF(13.0, 19.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_zoom_in(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ffffff")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QRectF(4.0, 4.0, 11.5, 11.5))
        p.drawLine(QPointF(12.5, 12.5), QPointF(20.0, 20.0))
        # Plus inside
        p.drawLine(QPointF(9.75, 7.0), QPointF(9.75, 12.5))
        p.drawLine(QPointF(7.0, 9.75), QPointF(12.5, 9.75))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_zoom_out(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ffffff")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QRectF(4.0, 4.0, 11.5, 11.5))
        p.drawLine(QPointF(12.5, 12.5), QPointF(20.0, 20.0))
        # Minus inside
        p.drawLine(QPointF(7.0, 9.75), QPointF(12.5, 9.75))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_eyedropper(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#cbd5e1")
        p.save()
        p.translate(13, 13)
        p.rotate(45)
        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(-2.5, -4.0, 5.0, 10.0), 1.0, 1.0)
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(-3.5, -9.0, 7.0, 5.0), 2.0, 2.0)
        tip = QPainterPath()
        tip.moveTo(-1.5, 6.0)
        tip.lineTo(0.0, 9.0)
        tip.lineTo(1.5, 6.0)
        p.drawPath(tip)
        p.restore()
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_palette_grid(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        p.setPen(QPen(QColor("#475569"), 1.2))
        p.setBrush(QBrush(QColor(30, 41, 59, 120)))
        p.drawEllipse(QRectF(3.5, 3.5, 19.0, 19.0))
        colors = [
            "#ef4444", "#f97316", "#facc15",
            "#22c55e", "#06b6d4", "#3b82f6",
            "#a855f7", "#ec4899", "#f43f5e"
        ]
        p.setPen(Qt.PenStyle.NoPen)
        idx = 0
        for row in range(3):
            for col in range(3):
                cx = 8.5 + col * 4.5
                cy = 8.5 + row * 4.5
                p.setBrush(QBrush(QColor(colors[idx % len(colors)])))
                p.drawEllipse(QPointF(cx, cy), 1.6, 1.6)
                idx += 1
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pen_rack(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#94a3b8")
        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for offset_x in (6.5, 13.0, 19.5):
            path = QPainterPath()
            path.moveTo(offset_x - 2.5, 18.0)
            path.lineTo(offset_x - 2.5, 10.0)
            path.lineTo(offset_x, 5.0)
            path.lineTo(offset_x + 2.5, 10.0)
            path.lineTo(offset_x + 2.5, 18.0)
            p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pen_star(color: str = None, star_color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#cbd5e1")
        st_col = QColor(star_color or color or "#cbd5e1")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

        # Tilted pen shaft and nib (pointing to bottom-left)
        pen_path = QPainterPath()
        pen_path.moveTo(6.0, 18.0)
        pen_path.lineTo(6.5, 14.5)
        pen_path.lineTo(13.5, 6.0)
        pen_path.arcTo(QRectF(12.5, 4.0, 6.0, 5.0), 135, 180)
        pen_path.lineTo(11.0, 15.0)
        pen_path.lineTo(6.0, 18.0)
        p.drawPath(pen_path)

        # Star outline at the bottom right
        p.setPen(QPen(st_col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        cx, cy = 16.5, 16.5
        r_out, r_in = 4.6, 2.1
        star_path = QPainterPath()
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            angle = -math.pi / 2.0 + i * (math.pi / 5.0)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0:
                star_path.moveTo(x, y)
            else:
                star_path.lineTo(x, y)
        star_path.closeSubpath()
        p.drawPath(star_path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_brush(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        # Handle (angled wooden handle from top-right towards center)
        p.setPen(QPen(QColor("#94a3b8"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(20.0, 5.0), QPointF(14.0, 11.0))
        # Ferrule (silver collar)
        p.setPen(QPen(QColor("#cbd5e1"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap))
        p.drawLine(QPointF(13.5, 11.5), QPointF(11.5, 13.5))
        # Brush head / bristles (accent colored)
        path = QPainterPath()
        path.moveTo(11.5, 13.5)
        path.lineTo(7.5, 17.5)
        path.quadTo(5.0, 20.0, 5.5, 20.5)
        path.quadTo(6.0, 21.0, 8.5, 18.5)
        path.lineTo(13.5, 11.5)
        path.closeSubpath()
        p.setBrush(QBrush(col))
        p.setPen(QPen(col, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        # Small paint dab at the tip
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(4.0, 19.5, 3.0, 3.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_attachment():
        pix, p = AuraIconFactory._base()
        p.save()
        p.translate(13, 13)
        p.rotate(45)
        p.setPen(QPen(QColor("#a78bfa"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        # Clean paperclip curve
        path.moveTo(-4.0, 4.0)
        path.lineTo(-4.0, -5.0)
        path.arcTo(QRectF(-4.0, -9.0, 8.0, 8.0), 180, -180)
        path.lineTo(4.0, 5.5)
        path.arcTo(QRectF(-2.0, 2.5, 6.0, 6.0), 0, -180)
        path.lineTo(1.0, -3.5)
        p.drawPath(path)
        p.restore()
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_dock_side(to_side="right", color=None):
        pix, p = AuraIconFactory._base()
        col = QColor(color) if color else QColor("#e2e8f0")
        accent = QColor("#38bdf8")

        # Display / window frame outline
        p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(3.5, 4.5, 19.0, 17.0), 3.0, 3.0)

        # Highlight dock panel and direction arrow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        if to_side == "right":
            # Right-side dock highlight
            p.drawRoundedRect(QRectF(16.5, 5.5, 5.0, 15.0), 1.5, 1.5)
            # Arrow pointing right
            p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            path = QPainterPath()
            path.moveTo(7.5, 13.0)
            path.lineTo(13.0, 13.0)
            path.moveTo(11.0, 10.5)
            path.lineTo(13.0, 13.0)
            path.lineTo(11.0, 15.5)
            p.drawPath(path)
        else:
            # Left-side dock highlight
            p.drawRoundedRect(QRectF(4.5, 5.5, 5.0, 15.0), 1.5, 1.5)
            # Arrow pointing left
            p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            path = QPainterPath()
            path.moveTo(18.5, 13.0)
            path.lineTo(13.0, 13.0)
            path.moveTo(15.0, 10.5)
            path.lineTo(13.0, 13.0)
            path.lineTo(15.0, 15.5)
            p.drawPath(path)

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_insert(color=None):
        pix, p = AuraIconFactory._base()
        c = QColor(color) if color else QColor("#38bdf8")
        p.setPen(QPen(c, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        # Crisp modern plus symbol
        p.drawLine(13, 6, 13, 20)
        p.drawLine(6, 13, 20, 13)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_table():
        pix, p = AuraIconFactory._base()
        col = QColor("#e2e8f0")
        accent = QColor("#38bdf8")
        # Outer table frame
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4.0, 5.0, 18.0, 16.0), 2.0, 2.0)
        # Header separator
        p.setPen(QPen(accent, 1.5, Qt.PenStyle.SolidLine))
        p.drawLine(4, 10, 22, 10)
        # Middle row line
        p.setPen(QPen(col, 1.2, Qt.PenStyle.SolidLine))
        p.drawLine(4, 15, 22, 15)
        # Vertical column lines
        p.drawLine(10, 5, 10, 21)
        p.drawLine(16, 5, 16, 21)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_emoji(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#e2e8f0")
        accent = QColor("#f59e0b") if not color else col
        # Crisp modern vector outline circle
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(4.0, 4.0, 18.0, 18.0))
        # Eyes
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QRectF(8.2, 9.2, 2.3, 2.5))
        p.drawEllipse(QRectF(15.5, 9.2, 2.3, 2.5))
        # Crisp vector smile curve
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(accent, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(8.5, 14.5)
        path.quadTo(13.0, 18.5, 17.5, 14.5)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_voice_recording(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(10.0, 4.0, 6.0, 11.0), 3.0, 3.0)
        path = QPainterPath()
        path.arcMoveTo(QRectF(7.0, 7.0, 12.0, 10.5), 190)
        path.arcTo(QRectF(7.0, 7.0, 12.0, 10.5), 190, 160)
        p.drawPath(path)
        p.drawLine(QPointF(13.0, 17.5), QPointF(13.0, 21.0))
        p.drawLine(QPointF(9.5, 21.0), QPointF(16.5, 21.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_image(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(3.5, 4.5, 19.0, 17.0), 3.0, 3.0)
        p.drawEllipse(QRectF(14.8, 7.5, 3.4, 3.4))
        m = QPainterPath()
        m.moveTo(3.5, 18.0)
        m.lineTo(8.5, 12.5)
        m.lineTo(13.0, 16.5)
        m.lineTo(16.0, 13.5)
        m.lineTo(22.5, 18.5)
        p.drawPath(m)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_camera(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(3.5, 7.5, 19.0, 14.0), 3.0, 3.0)
        p.drawRoundedRect(QRectF(8.0, 5.0, 5.0, 3.0), 1.0, 1.0)
        p.drawEllipse(QRectF(9.5, 11.0, 7.0, 7.0))
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(12.0, 13.5, 2.0, 2.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_scan(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(4.0, 8.5), QPointF(4.0, 5.0))
        p.drawLine(QPointF(4.0, 5.0), QPointF(7.5, 5.0))
        p.drawLine(QPointF(18.5, 5.0), QPointF(22.0, 5.0))
        p.drawLine(QPointF(22.0, 5.0), QPointF(22.0, 8.5))
        p.drawLine(QPointF(4.0, 17.5), QPointF(4.0, 21.0))
        p.drawLine(QPointF(4.0, 21.0), QPointF(7.5, 21.0))
        p.drawLine(QPointF(18.5, 21.0), QPointF(22.0, 21.0))
        p.drawLine(QPointF(22.0, 21.0), QPointF(22.0, 17.5))
        p.drawRoundedRect(QRectF(8.0, 8.0, 10.0, 10.0), 1.5, 1.5)
        p.drawLine(QPointF(10.5, 11.0), QPointF(15.5, 11.0))
        p.drawLine(QPointF(10.5, 14.0), QPointF(13.5, 14.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_audio(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.save()
        p.translate(8.5, 17.0)
        p.rotate(-25)
        p.setBrush(QBrush(col))
        p.drawEllipse(QRectF(-3.2, -2.2, 6.4, 4.4))
        p.restore()
        p.drawLine(QPointF(11.5, 16.5), QPointF(11.5, 5.5))
        path = QPainterPath()
        path.moveTo(11.5, 5.5)
        path.cubicTo(16.5, 7.0, 18.0, 11.0, 17.0, 13.5)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_drawing(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(6.0, 12.0)
        path.cubicTo(4.0, 6.0, 12.0, 3.5, 18.0, 6.0)
        path.cubicTo(23.0, 8.0, 23.0, 16.0, 18.0, 19.5)
        path.cubicTo(14.0, 22.0, 12.0, 17.0, 9.0, 17.0)
        path.cubicTo(6.5, 17.0, 7.0, 15.0, 6.0, 12.0)
        p.drawPath(path)
        p.drawEllipse(QRectF(15.0, 13.5, 3.0, 3.0))
        p.drawEllipse(QRectF(9.0, 7.5, 2.0, 2.0))
        p.drawEllipse(QRectF(14.0, 7.0, 2.0, 2.0))
        p.drawEllipse(QRectF(8.0, 12.0, 2.0, 2.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_sticky_note(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(4.5, 7.0)
        path.quadTo(4.5, 4.5, 7.0, 4.5)
        path.lineTo(19.0, 4.5)
        path.quadTo(21.5, 4.5, 21.5, 7.0)
        path.lineTo(21.5, 14.5)
        path.lineTo(15.5, 20.5)
        path.lineTo(7.0, 20.5)
        path.quadTo(4.5, 20.5, 4.5, 18.0)
        path.closeSubpath()
        p.drawPath(path)
        flap = QPainterPath()
        flap.moveTo(15.5, 20.5)
        flap.lineTo(15.5, 15.0)
        flap.quadTo(15.5, 14.5, 16.0, 14.5)
        flap.lineTo(21.5, 14.5)
        p.drawPath(flap)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_table(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        pen = QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4.0, 5.0, 18.0, 16.0), 2.5, 2.5)
        p.drawLine(QPointF(4.0, 10.5), QPointF(22.0, 10.5))
        p.drawLine(QPointF(4.0, 15.5), QPointF(22.0, 15.5))
        p.drawLine(QPointF(10.0, 5.0), QPointF(10.0, 21.0))
        p.drawLine(QPointF(16.0, 5.0), QPointF(16.0, 21.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_mic():
        pix, p = AuraIconFactory._base()
        accent = QColor("#ec4899")
        col = QColor("#e2e8f0")
        # Mic capsule
        p.setPen(QPen(accent, 1.4, Qt.PenStyle.SolidLine))
        p.setBrush(QBrush(accent))
        p.drawRoundedRect(QRectF(9.5, 4.5, 7.0, 11.0), 3.5, 3.5)
        # Mic cradle arc
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        path = QPainterPath()
        path.arcMoveTo(QRectF(7.0, 7.0, 12.0, 11.0), 190)
        path.arcTo(QRectF(7.0, 7.0, 12.0, 11.0), 190, 160)
        p.drawPath(path)
        # Stand stem & base
        p.drawLine(13, 18, 13, 21)
        p.drawLine(9, 21, 17, 21)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_video():
        pix, p = AuraIconFactory._base()
        accent = QColor("#8b5cf6")
        col = QColor("#e2e8f0")
        # Camera body
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4.0, 6.5, 13.0, 13.0), 2.5, 2.5)
        # Lens triangle
        path = QPainterPath()
        path.moveTo(17.5, 10.5)
        path.lineTo(22.0, 7.5)
        path.lineTo(22.0, 18.5)
        path.lineTo(17.5, 15.5)
        path.closeSubpath()
        p.setBrush(QBrush(accent))
        p.setPen(QPen(accent, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        # Play glyph inside camera body
        play = QPainterPath()
        play.moveTo(8.5, 10.0)
        play.lineTo(13.0, 13.0)
        play.lineTo(8.5, 16.0)
        play.closeSubpath()
        p.setBrush(QBrush(accent))
        p.drawPath(play)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_url():
        pix, p = AuraIconFactory._base()
        col = QColor("#38bdf8")
        # Globe outline
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(4.5, 4.5, 17.0, 17.0))
        # Equator
        p.drawLine(4, 13, 22, 13)
        # Longitude oval
        p.drawEllipse(QRectF(8.0, 4.5, 10.0, 17.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_fit_page(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Outer document rectangle
        p.drawRoundedRect(QRectF(6.0, 3.5, 14.0, 19.0), 2.0, 2.0)
        # Inner fit arrows pointing inward
        p.drawLine(10, 8, 13, 8)
        p.drawLine(13, 8, 13, 11)
        p.drawLine(16, 18, 13, 18)
        p.drawLine(13, 18, 13, 15)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_fit_width(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Left and right vertical margin lines
        p.drawLine(4, 5, 4, 21)
        p.drawLine(22, 5, 22, 21)
        # Horizontal expanding bidirectional arrow
        p.drawLine(6, 13, 20, 13)
        # Left arrowhead
        p.drawLine(6, 13, 9, 10)
        p.drawLine(6, 13, 9, 16)
        # Right arrowhead
        p.drawLine(20, 13, 17, 10)
        p.drawLine(20, 13, 17, 16)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_speech(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(col))
        # Megaphone / Speaker body
        speaker = QPainterPath()
        speaker.moveTo(5, 10)
        speaker.lineTo(9, 10)
        speaker.lineTo(14, 6)
        speaker.lineTo(14, 20)
        speaker.lineTo(9, 16)
        speaker.lineTo(5, 16)
        speaker.closeSubpath()
        p.drawPath(speaker)
        # Sound waves
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(14.0, 9.0, 6.0, 8.0), -60 * 16, 120 * 16)
        p.drawArc(QRectF(15.5, 6.5, 9.0, 13.0), -60 * 16, 120 * 16)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_headphones(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Headband arc
        p.drawArc(QRectF(5.0, 4.0, 16.0, 15.0), 0 * 16, 180 * 16)
        # Left ear cup
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(3.5, 11.5, 4.5, 8.5), 2.2, 2.2)
        # Right ear cup
        p.drawRoundedRect(QRectF(18.0, 11.5, 4.5, 8.5), 2.2, 2.2)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_play(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(col))
        path = QPainterPath()
        path.moveTo(8.5, 6.0)
        path.lineTo(19.0, 13.0)
        path.lineTo(8.5, 20.0)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pause(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(7.5, 6.0, 3.5, 14.0), 1.6, 1.6)
        p.drawRoundedRect(QRectF(15.0, 6.0, 3.5, 14.0), 1.6, 1.6)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_stop(color: str = None) -> QIcon:
        """Medyada Durdur İkonu - Dolgulu Kare"""
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(5.5, 5.5, 13.0, 13.0), 2.0, 2.0)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_nav_back(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(15, 6, 8, 13)
        p.drawLine(8, 13, 15, 20)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_nav_forward(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(10, 6, 17, 13)
        p.drawLine(17, 13, 10, 20)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_first_page(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(6, 6, 6, 20)
        p.drawLine(17, 6, 10, 13)
        p.drawLine(10, 13, 17, 20)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_last_page(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(19, 6, 19, 20)
        p.drawLine(8, 6, 15, 13)
        p.drawLine(15, 13, 8, 20)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_reading_mode(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#fbbf24")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        book = QPainterPath()
        book.moveTo(13, 8)
        book.lineTo(13, 20)
        book.moveTo(13, 8)
        book.quadTo(8, 6, 4, 8)
        book.lineTo(4, 18)
        book.quadTo(8, 16, 13, 18)
        book.moveTo(13, 8)
        book.quadTo(18, 6, 22, 8)
        book.lineTo(22, 18)
        book.quadTo(18, 16, 13, 18)
        p.drawPath(book)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_reading_dark(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        moon = QPainterPath()
        moon.moveTo(16, 5)
        moon.cubicTo(10, 6, 8, 12, 10, 18)
        moon.cubicTo(12, 21, 15, 22, 18, 21)
        moon.cubicTo(14, 19, 13, 13, 16, 9)
        moon.closeSubpath()
        p.drawPath(moon)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_reading_sepia(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f97316")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        book = QPainterPath()
        book.moveTo(13, 9)
        book.lineTo(13, 20)
        book.moveTo(13, 9)
        book.quadTo(8, 7, 4, 9)
        book.lineTo(4, 18)
        book.quadTo(8, 16, 13, 18)
        book.moveTo(13, 9)
        book.quadTo(18, 7, 22, 9)
        book.lineTo(22, 18)
        book.quadTo(18, 16, 13, 18)
        p.drawPath(book)
        p.drawEllipse(QRectF(11, 4, 4, 4))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_gif(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4.5, 4.5, 17.0, 17.0), 3.0, 3.0)
        p.drawEllipse(QRectF(8.0, 8.0, 3.0, 3.0))
        mountains = QPainterPath()
        mountains.moveTo(5.5, 18.0)
        mountains.lineTo(10.0, 13.5)
        mountains.lineTo(13.5, 17.0)
        mountains.lineTo(17.0, 12.5)
        mountains.lineTo(20.5, 16.5)
        p.drawPath(mountains)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_comments(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f59e0b")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        bubble = QPainterPath()
        bubble.moveTo(5.0, 16.5)
        bubble.lineTo(5.0, 7.5)
        bubble.arcTo(5.0, 5.5, 4.0, 4.0, 180, -90)
        bubble.lineTo(19.0, 5.5)
        bubble.arcTo(17.0, 5.5, 4.0, 4.0, 90, -90)
        bubble.lineTo(21.0, 14.5)
        bubble.arcTo(17.0, 12.5, 4.0, 4.0, 0, -90)
        bubble.lineTo(9.5, 16.5)
        bubble.lineTo(5.0, 20.5)
        bubble.closeSubpath()
        p.drawPath(bubble)
        p.drawLine(QPointF(8.5, 9.5), QPointF(17.5, 9.5))
        p.drawLine(QPointF(8.5, 13.0), QPointF(14.5, 13.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_doc_properties(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f1f5f9")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Document sheet
        doc = QPainterPath()
        doc.moveTo(6, 4)
        doc.lineTo(15, 4)
        doc.lineTo(20, 9)
        doc.lineTo(20, 21)
        doc.lineTo(6, 21)
        doc.closeSubpath()
        p.drawPath(doc)
        p.drawLine(15, 4, 15, 9)
        p.drawLine(15, 9, 20, 9)
        # Info 'i' symbol
        p.drawLine(13, 12, 13, 12)
        p.drawLine(13, 14, 13, 18)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_home(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(QPen(clr, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(4, 13); path.lineTo(13, 5); path.lineTo(22, 13)
        p.drawPath(path)
        p.drawRoundedRect(QRectF(6.5, 12.5, 13, 9), 1.5, 1.5)
        p.drawLine(13, 16, 13, 21)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_folder(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(QPen(clr, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(4, 8)
        path.lineTo(10, 8)
        path.lineTo(12, 10)
        path.lineTo(22, 10)
        path.lineTo(22, 20)
        path.lineTo(4, 20)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_all_grid(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(clr))
        p.drawRoundedRect(QRectF(4, 5, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(10.75, 5, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(17.5, 5, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(4, 11.5, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(10.75, 11.5, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(17.5, 11.5, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(4, 18, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(10.75, 18, 4.5, 4.5), 1, 1)
        p.drawRoundedRect(QRectF(17.5, 18, 4.5, 4.5), 1, 1)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_chevron_up(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(QPen(clr, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(6, 16); path.lineTo(13, 9); path.lineTo(20, 16)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_chevron_down(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(QPen(clr, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(6, 10); path.lineTo(13, 17); path.lineTo(20, 10)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_chevron_left(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(QPen(clr, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(15, 6); path.lineTo(9, 13); path.lineTo(15, 20)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_chevron_right(color=None):
        pix, p = AuraIconFactory._base()
        clr = QColor(color) if color else QColor(AuraGlyphEngine.theme_text)
        p.setPen(QPen(clr, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(11, 6); path.lineTo(17, 13); path.lineTo(11, 20)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_compress(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        doc = QPainterPath()
        doc.moveTo(6.5, 21.0)
        doc.lineTo(6.5, 5.0)
        doc.lineTo(14.0, 5.0)
        doc.lineTo(19.5, 10.5)
        doc.lineTo(19.5, 21.0)
        doc.closeSubpath()
        p.drawPath(doc)
        fold = QPainterPath()
        fold.moveTo(14.0, 5.0)
        fold.lineTo(14.0, 10.5)
        fold.lineTo(19.5, 10.5)
        p.drawPath(fold)
        star = QPainterPath()
        cx, cy = 13.0, 15.5
        r_out, r_in = 3.3, 1.5
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            angle = -math.pi / 2.0 + i * (math.pi / 5.0)
            pt = QPointF(cx + r * math.cos(angle), cy + r * math.sin(angle))
            if i == 0:
                star.moveTo(pt)
            else:
                star.lineTo(pt)
        star.closeSubpath()
        p.drawPath(star)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_keyboard_shortcuts():
        pix, p = AuraIconFactory._base()
        # Keyboard body
        p.setPen(QPen(QColor('#94a3b8'), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor('#1e293b')))
        p.drawRoundedRect(QRectF(3.0, 6.0, 20.0, 14.0), 2.5, 2.5)

        # Key grid
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor('#38bdf8')))
        # Row 1 keys
        for x in (5.5, 9.5, 13.5, 17.5):
            p.drawRoundedRect(QRectF(x, 8.5, 2.5, 2.5), 0.5, 0.5)
        # Row 2 keys
        for x in (5.5, 9.5, 13.5, 17.5):
            p.drawRoundedRect(QRectF(x, 12.0, 2.5, 2.5), 0.5, 0.5)
        # Spacebar
        p.drawRoundedRect(QRectF(7.5, 15.5, 10.5, 2.0), 0.5, 0.5)

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_check(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(5, 13)
        path.lineTo(9.5, 17.5)
        path.lineTo(19, 7)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_menu_hamburger(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#475569")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for y in (7.5, 13.0, 18.5):
            p.drawLine(QPointF(5.0, y), QPointF(21.0, y))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_export_pdf(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0ea5e9")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        doc = QPainterPath()
        doc.moveTo(6.5, 21.0)
        doc.lineTo(6.5, 5.0)
        doc.lineTo(14.0, 5.0)
        doc.lineTo(19.5, 10.5)
        doc.lineTo(19.5, 21.0)
        doc.closeSubpath()
        p.drawPath(doc)
        fold = QPainterPath()
        fold.moveTo(14.0, 5.0)
        fold.lineTo(14.0, 10.5)
        fold.lineTo(19.5, 10.5)
        p.drawPath(fold)
        p.drawLine(QPointF(9.5, 13.5), QPointF(16.5, 13.5))
        p.drawLine(QPointF(9.5, 17.0), QPointF(14.5, 17.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_fill_sign(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.save()
        p.translate(13.0, 13.0)
        p.rotate(45)
        body = QPainterPath()
        body.moveTo(-2.5, 5.2)
        body.lineTo(0.0, 9.0)
        body.lineTo(2.5, 5.2)
        body.lineTo(2.5, -6.5)
        body.arcTo(-2.5, -9.0, 5.0, 5.0, 0, 180)
        body.lineTo(-2.5, 5.2)
        p.drawPath(body)
        p.drawLine(QPointF(-2.5, 5.2), QPointF(2.5, 5.2))
        p.restore()
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_combine_files(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        back = QPainterPath()
        back.moveTo(10.5, 5.0)
        back.lineTo(6.5, 5.0)
        back.lineTo(6.5, 17.0)
        back.lineTo(10.5, 17.0)
        p.drawPath(back)
        front = QPainterPath()
        front.moveTo(10.5, 21.0)
        front.lineTo(10.5, 9.0)
        front.lineTo(15.5, 9.0)
        front.lineTo(19.5, 13.0)
        front.lineTo(19.5, 21.0)
        front.closeSubpath()
        p.drawPath(front)
        fold = QPainterPath()
        fold.moveTo(15.5, 9.0)
        fold.lineTo(15.5, 13.0)
        fold.lineTo(19.5, 13.0)
        p.drawPath(fold)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_prepare_form(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(9.5, 5.0, 7.0, 7.0))
        shoulders = QPainterPath()
        shoulders.moveTo(5.5, 20.5)
        shoulders.quadTo(7.5, 15.5, 13.0, 15.5)
        shoulders.quadTo(18.5, 15.5, 20.5, 20.5)
        p.drawPath(shoulders)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_stamp(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#06b6d4")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = 13.0, 13.0
        badge = QPainterPath()
        num_points = 8
        r_outer = 8.5
        r_inner = 7.0
        for i in range(num_points * 2):
            r = r_outer if i % 2 == 0 else r_inner
            ang = i * (math.pi / num_points)
            pt = QPointF(cx + r * math.cos(ang), cy + r * math.sin(ang))
            if i == 0:
                badge.moveTo(pt)
            else:
                badge.lineTo(pt)
        badge.closeSubpath()
        p.drawPath(badge)
        chk = QPainterPath()
        chk.moveTo(9.5, 13.0)
        chk.lineTo(12.0, 15.5)
        chk.lineTo(16.5, 10.5)
        p.drawPath(chk)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_certificate(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0284c7")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Seal circle
        p.drawEllipse(QRectF(6, 4, 14, 14))
        # Ribbon tails
        tail1 = QPainterPath()
        tail1.moveTo(10, 16)
        tail1.lineTo(8, 22)
        tail1.lineTo(11, 20)
        p.drawPath(tail1)
        tail2 = QPainterPath()
        tail2.moveTo(16, 16)
        tail2.lineTo(18, 22)
        tail2.lineTo(15, 20)
        p.drawPath(tail2)
        # Star or check in center
        p.drawLine(QPointF(10.5, 11), QPointF(12.5, 13))
        p.drawLine(QPointF(12.5, 13), QPointF(16, 9))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_extract(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        box = QPainterPath()
        box.moveTo(16.0, 7.5)
        box.lineTo(8.5, 7.5)
        box.arcTo(5.5, 7.5, 6.0, 6.0, 90, 90)
        box.lineTo(5.5, 12.5)
        box.arcTo(5.5, 12.5, 6.0, 6.0, 180, 90)
        box.lineTo(16.0, 18.5)
        p.drawPath(box)
        p.drawLine(QPointF(10.5, 13.0), QPointF(20.5, 13.0))
        p.drawLine(QPointF(16.5, 9.5), QPointF(20.5, 13.0))
        p.drawLine(QPointF(16.5, 16.5), QPointF(20.5, 13.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_split_page(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#475569")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(4, 5, 8, 16), 1.5, 1.5)
        p.drawRoundedRect(QRectF(14, 5, 8, 16), 1.5, 1.5)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_replace_page(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#475569")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Two curved swap arrows
        path = QPainterPath()
        path.moveTo(6, 9)
        path.lineTo(19, 9)
        path.lineTo(16, 6)
        path.moveTo(20, 17)
        path.lineTo(7, 17)
        path.lineTo(10, 20)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_info(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#64748b")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawEllipse(QRectF(4, 4, 18, 18))
        p.drawPoint(QPointF(13, 9))
        p.drawLine(QPointF(13, 12), QPointF(13, 17))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_warning(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f59e0b")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        triangle = QPainterPath()
        triangle.moveTo(13, 4)
        triangle.lineTo(22, 21)
        triangle.lineTo(4, 21)
        triangle.closeSubpath()
        p.drawPath(triangle)
        p.drawLine(QPointF(13, 10), QPointF(13, 15))
        p.drawPoint(QPointF(13, 18))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_cloud_share(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#64748b")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        cloud = QPainterPath()
        cloud.moveTo(7, 18)
        cloud.lineTo(19, 18)
        cloud.arcTo(17, 13, 5, 5, 270, 180)
        cloud.arcTo(11, 7, 8, 8, 30, 140)
        cloud.arcTo(4, 11, 6, 6, 90, 150)
        cloud.closeSubpath()
        p.drawPath(cloud)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pptx(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ea580c")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Presentation slide frame
        p.drawRoundedRect(QRectF(4, 5, 18, 14), 2, 2)
        # Pie chart slice or bar
        p.drawLine(QPointF(8, 14), QPointF(8, 11))
        p.drawLine(QPointF(12, 14), QPointF(12, 9))
        p.drawLine(QPointF(16, 14), QPointF(16, 12))
        # Stand legs
        p.drawLine(QPointF(10, 19), QPointF(8, 22))
        p.drawLine(QPointF(16, 19), QPointF(18, 22))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_html(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0284c7")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # < code >
        path = QPainterPath()
        path.moveTo(9, 8)
        path.lineTo(5, 13)
        path.lineTo(9, 18)
        path.moveTo(17, 8)
        path.lineTo(21, 13)
        path.lineTo(17, 18)
        # / slash
        path.moveTo(15, 7)
        path.lineTo(11, 19)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_txt(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#64748b")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(5, 4, 16, 18), 2, 2)
        p.drawLine(QPointF(8, 9), QPointF(18, 9))
        p.drawLine(QPointF(8, 13), QPointF(18, 13))
        p.drawLine(QPointF(8, 17), QPointF(14, 17))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_eps(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#8b5cf6")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Pen nib
        path = QPainterPath()
        path.moveTo(6, 20)
        path.lineTo(11, 15)
        path.lineTo(17, 7)
        path.lineTo(19, 9)
        path.lineTo(13, 17)
        path.lineTo(6, 20)
        p.drawPath(path)
        p.drawPoint(QPointF(10, 16))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_bates(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # # symbol
        p.drawLine(QPointF(9, 6), QPointF(7, 20))
        p.drawLine(QPointF(17, 6), QPointF(15, 20))
        p.drawLine(QPointF(6, 10), QPointF(20, 10))
        p.drawLine(QPointF(5, 16), QPointF(19, 16))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_header_footer(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ec4899")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(5, 4, 16, 18), 2, 2)
        p.drawLine(QPointF(8, 7), QPointF(18, 7))
        p.drawLine(QPointF(8, 19), QPointF(18, 19))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_guided_actions(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f59e0b")
        p.setPen(QPen(col, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(5, 21), QPointF(15, 11))
        p.setBrush(QBrush(col))
        p.drawEllipse(QRectF(14, 10, 3, 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(18, 5), QPointF(18, 9))
        p.drawLine(QPointF(16, 7), QPointF(20, 7))
        p.drawLine(QPointF(10, 5), QPointF(12, 7))
        p.drawLine(QPointF(21, 13), QPointF(23, 15))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_accessibility(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawEllipse(QRectF(4, 4, 18, 18))
        p.setBrush(QBrush(col))
        p.drawEllipse(QRectF(11.5, 7, 3, 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(7, 12), QPointF(19, 12))
        p.drawLine(QPointF(13, 12), QPointF(13, 16))
        p.drawLine(QPointF(13, 16), QPointF(10, 20))
        p.drawLine(QPointF(13, 16), QPointF(16, 20))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_star(filled: bool = False, color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or ("#f59e0b" if filled else "#94a3b8"))
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if filled:
            p.setBrush(QBrush(col))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)

        path = QPainterPath()
        cx, cy = 12.0, 12.0
        r_outer = 7.8
        r_inner = 3.6
        points = []
        for i in range(10):
            r = r_outer if i % 2 == 0 else r_inner
            angle = -math.pi / 2 + i * (math.pi / 5)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            points.append(QPointF(x, y))
        path.moveTo(points[0])
        for pt in points[1:]:
            path.lineTo(pt)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_share(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ec4899")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(5.0, 11.0, 4.0, 4.0))
        p.drawEllipse(QRectF(17.0, 5.0, 4.0, 4.0))
        p.drawEllipse(QRectF(17.0, 17.0, 4.0, 4.0))
        p.drawLine(QPointF(8.6, 12.0), QPointF(17.4, 7.8))
        p.drawLine(QPointF(8.6, 14.0), QPointF(17.4, 18.2))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_standards(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0ea5e9")
        p.setPen(QPen(col, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(5, 4, 16, 18), 2, 2)
        p.drawEllipse(QRectF(9, 8, 8, 8))
        p.drawLine(QPointF(11, 12), QPointF(12.5, 13.5))
        p.drawLine(QPointF(12.5, 13.5), QPointF(15, 10.5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_search_index(color: str = None) -> QIcon:
        return AuraIconFactory.icon_share(color)

    @staticmethod
    def icon_code(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        lb = QPainterPath()
        lb.moveTo(11.0, 5.5)
        lb.quadTo(8.0, 5.5, 8.0, 9.5)
        lb.quadTo(8.0, 12.0, 5.5, 13.0)
        lb.quadTo(8.0, 14.0, 8.0, 16.5)
        lb.quadTo(8.0, 20.5, 11.0, 20.5)
        p.drawPath(lb)
        rb = QPainterPath()
        rb.moveTo(15.0, 5.5)
        rb.quadTo(18.0, 5.5, 18.0, 9.5)
        rb.quadTo(18.0, 12.0, 20.5, 13.0)
        rb.quadTo(18.0, 14.0, 18.0, 16.5)
        rb.quadTo(18.0, 20.5, 15.0, 20.5)
        p.drawPath(rb)
        p.end()
        return QIcon(pix)

    icon_javascript = icon_code

    @staticmethod
    def icon_translate(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(8.0, 6.0), QPointF(8.0, 7.5))
        p.drawLine(QPointF(4.5, 8.5), QPointF(11.5, 8.5))
        p.drawLine(QPointF(10.0, 9.5), QPointF(5.5, 15.0))
        p.drawLine(QPointF(6.0, 10.5), QPointF(11.5, 15.0))
        p.drawLine(QPointF(13.0, 19.5), QPointF(16.5, 10.5))
        p.drawLine(QPointF(16.5, 10.5), QPointF(20.0, 19.5))
        p.drawLine(QPointF(14.5, 16.5), QPointF(18.5, 16.5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_discord(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#5865f2")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Controller/bubble outline
        path = QPainterPath()
        path.moveTo(6, 10)
        path.quadTo(13, 7, 20, 10)
        path.lineTo(21, 18)
        path.lineTo(17, 16)
        path.lineTo(15, 18)
        path.lineTo(11, 18)
        path.lineTo(9, 16)
        path.lineTo(5, 18)
        path.closeSubpath()
        p.drawPath(path)
        p.drawPoint(QPointF(10, 13))
        p.drawPoint(QPointF(16, 13))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_github(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#24292f")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawEllipse(QRectF(5, 5, 16, 16))
        # Inverted cat ears / curve
        path = QPainterPath()
        path.moveTo(8, 17)
        path.quadTo(13, 13, 18, 17)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_web(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0284c7")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawEllipse(QRectF(4, 4, 18, 18))
        p.drawLine(QPointF(4, 13), QPointF(22, 13))
        p.drawEllipse(QRectF(8, 4, 10, 18))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pdf(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#ef4444")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Document sheet with folded top-right corner
        path = QPainterPath()
        path.moveTo(6, 4)
        path.lineTo(15, 4)
        path.lineTo(20, 9)
        path.lineTo(20, 22)
        path.lineTo(6, 22)
        path.closeSubpath()
        p.drawPath(path)
        # Fold corner line
        p.drawLine(QPointF(15, 4), QPointF(15, 9))
        p.drawLine(QPointF(15, 9), QPointF(20, 9))
        # Internal text lines
        p.drawLine(QPointF(9, 14), QPointF(17, 14))
        p.drawLine(QPointF(9, 18), QPointF(14, 18))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_folder_open(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#64748b")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(4, 9)
        path.lineTo(4, 21)
        path.lineTo(22, 21)
        path.lineTo(22, 12)
        path.lineTo(13, 12)
        path.lineTo(10, 9)
        path.closeSubpath()
        p.drawPath(path)
        # Tab top line
        p.drawLine(QPointF(4, 9), QPointF(10, 9))
        p.end()
        return QIcon(pix)

    icon_open = icon_folder_open

    @staticmethod
    def icon_image_gallery(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#0284c7")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Back picture frame
        p.drawRoundedRect(QRectF(3, 4, 14, 13), 2, 2)
        # Front picture frame overlapping
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(7, 8, 14, 13), 2, 2)
        # Sun & mountain inside front picture
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#ffffff"), 1.4))
        p.drawPoint(QPointF(11, 12))
        path = QPainterPath()
        path.moveTo(9, 18)
        path.lineTo(13, 14)
        path.lineTo(15, 16)
        path.lineTo(18, 13)
        path.lineTo(20, 18)
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_pin(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#94a3b8")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 40)))
        path = QPainterPath()
        path.moveTo(8, 5)
        path.lineTo(18, 5)
        path.lineTo(16, 12)
        path.lineTo(19, 14)
        path.lineTo(14, 14)
        path.lineTo(13, 21)
        path.lineTo(12, 14)
        path.lineTo(7, 14)
        path.lineTo(10, 12)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_unpin(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#94a3b8")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(5, 7, 12, 12), 2, 2)
        p.drawLine(QPointF(13, 5), QPointF(20, 5))
        p.drawLine(QPointF(20, 5), QPointF(20, 12))
        p.drawLine(QPointF(14, 11), QPointF(20, 5))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_cross(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7, 7), QPointF(19, 19))
        p.drawLine(QPointF(19, 7), QPointF(7, 19))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_dot(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QRectF(4, 4, 18, 18))
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(11, 11, 4, 4))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_line(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(5, 13), QPointF(21, 13))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_date(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(QRectF(4, 4, 18, 18))
        p.drawLine(QPointF(13, 8), QPointF(13, 13))
        p.drawLine(QPointF(13, 13), QPointF(17, 13))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_signature(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(5, 17)
        path.cubicTo(8, 17, 9, 10, 11, 10)
        path.cubicTo(13, 10, 12, 17, 15, 17)
        path.cubicTo(18, 17, 19, 13, 21, 13)
        p.drawPath(path)
        p.drawLine(QPointF(5, 20), QPointF(21, 20))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_initials(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(6, 17)
        path.cubicTo(8, 17, 9, 11, 11, 11)
        path.cubicTo(12.5, 11, 12, 17, 14, 17)
        path.cubicTo(16, 17, 17, 12, 19, 12)
        p.drawPath(path)
        p.drawLine(QPointF(5, 20), QPointF(20, 20))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_text_tool(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#c084fc")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap))
        p.drawLine(QPointF(6, 7), QPointF(20, 7))
        p.drawLine(QPointF(6, 7), QPointF(6, 10))
        p.drawLine(QPointF(20, 7), QPointF(20, 10))
        p.drawLine(QPointF(13, 7), QPointF(13, 19))
        p.drawLine(QPointF(10, 19), QPointF(16, 19))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_move_left(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#388bfd")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(19, 13), QPointF(7, 13))
        p.drawLine(QPointF(12, 8), QPointF(7, 13))
        p.drawLine(QPointF(12, 18), QPointF(7, 13))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_move_right(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#388bfd")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(7, 13), QPointF(19, 13))
        p.drawLine(QPointF(14, 8), QPointF(19, 13))
        p.drawLine(QPointF(14, 18), QPointF(19, 13))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_insert_pdf(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#10b981")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(4, 3, 13, 18), 2, 2)
        p.setPen(QPen(QColor(color or "#10b981"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(18, 16), QPointF(24, 16))
        p.drawLine(QPointF(21, 13), QPointF(21, 19))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_duplicate(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#8b5cf6")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawRoundedRect(QRectF(8, 3, 14, 16), 2, 2)
        p.setBrush(QBrush(QColor(0, 0, 0, 40)))
        p.drawRoundedRect(QRectF(4, 7, 14, 16), 2, 2)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_page_label(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f59e0b")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        path = QPainterPath()
        path.moveTo(5, 7)
        path.lineTo(14, 7)
        path.lineTo(21, 14)
        path.lineTo(14, 21)
        path.lineTo(5, 21)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(QBrush(col))
        p.drawEllipse(QRectF(8, 12, 3, 3))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_crop(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#06b6d4")
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Sol-Üst L köşe
        p.drawLine(QPointF(6, 3), QPointF(6, 18))
        p.drawLine(QPointF(6, 7), QPointF(21, 7))
        # Sağ-Alt L köşe
        p.drawLine(QPointF(18, 7), QPointF(18, 22))
        p.drawLine(QPointF(3, 17), QPointF(18, 17))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_auto_crop(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#06b6d4")
        p.setPen(QPen(col, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        # Kırpma çerçevesi
        p.drawRoundedRect(QRectF(4, 5, 14, 14), 2, 2)
        # Sağ üst köşede sihirli ışıltı / yıldız
        sparkle = QColor(color or "#38bdf8")
        p.setPen(QPen(sparkle, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(18, 4), QPointF(22, 4))
        p.drawLine(QPointF(20, 2), QPointF(20, 6))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_refresh(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#94a3b8")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.arcMoveTo(QRectF(5, 5, 14, 14), 45)
        path.arcTo(QRectF(5, 5, 14, 14), 45, 275)
        p.drawPath(path)
        arrow = QPainterPath()
        arrow.moveTo(17, 7)
        arrow.lineTo(19, 11)
        arrow.lineTo(15, 11)
        arrow.closeSubpath()
        p.setBrush(QBrush(col))
        p.drawPath(arrow)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_grip(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#94a3b8")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        for x in (9.0, 15.0):
            for y in (6.5, 12.0, 17.5):
                p.drawEllipse(QPointF(x, y), 1.6, 1.6)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_copy(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#38bdf8")
        p.setPen(QPen(col, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(8.0, 4.5, 12.0, 13.5), 2.0, 2.0)
        p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 30)))
        p.drawRoundedRect(QRectF(4.5, 7.5, 12.0, 13.5), 2.0, 2.0)
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_underline(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#22c55e")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(6.5, 5.0)
        path.lineTo(6.5, 12.0)
        path.arcTo(QRectF(6.5, 7.5, 13.0, 9.0), 180, 180)
        path.lineTo(19.5, 5.0)
        p.drawPath(path)
        p.drawLine(QPointF(5.0, 20.0), QPointF(21.0, 20.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_strikethrough(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#f43f5e")
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(17.5, 7.5)
        path.cubicTo(16.5, 4.5, 8.5, 4.5, 8.5, 9.0)
        path.cubicTo(8.5, 12.5, 17.5, 12.5, 17.5, 17.0)
        path.cubicTo(17.5, 21.5, 8.5, 21.5, 7.5, 18.0)
        p.drawPath(path)
        strike_pen = QPen(col, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(strike_pen)
        p.drawLine(QPointF(4.0, 13.0), QPointF(22.0, 13.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_upload(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#3b82f6")
        pen = QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(13.0, 5.5), QPointF(13.0, 16.5))
        p.drawLine(QPointF(8.5, 9.5), QPointF(13.0, 5.5))
        p.drawLine(QPointF(17.5, 9.5), QPointF(13.0, 5.5))
        p.drawLine(QPointF(5.5, 15.0), QPointF(5.5, 20.5))
        p.drawLine(QPointF(5.5, 20.5), QPointF(20.5, 20.5))
        p.drawLine(QPointF(20.5, 20.5), QPointF(20.5, 15.0))
        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_sparkle(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)

        # Ana 4 köseli AI yildizi (Primary 4-point star)
        path1 = QPainterPath()
        cx1, cy1 = 11.0, 14.5
        r_outer1 = 7.5
        path1.moveTo(cx1, cy1 - r_outer1)
        path1.quadTo(cx1, cy1, cx1 + r_outer1, cy1)
        path1.quadTo(cx1, cy1, cx1, cy1 + r_outer1)
        path1.quadTo(cx1, cy1, cx1 - r_outer1, cy1)
        path1.quadTo(cx1, cy1, cx1, cy1 - r_outer1)
        p.drawPath(path1)

        # Sag üstteki küçük parilti yildizi (Secondary small star)
        path2 = QPainterPath()
        cx2, cy2 = 19.5, 6.5
        r_outer2 = 4.2
        path2.moveTo(cx2, cy2 - r_outer2)
        path2.quadTo(cx2, cy2, cx2 + r_outer2, cy2)
        path2.quadTo(cx2, cy2, cx2, cy2 + r_outer2)
        path2.quadTo(cx2, cy2, cx2 - r_outer2, cy2)
        path2.quadTo(cx2, cy2, cx2, cy2 - r_outer2)
        p.drawPath(path2)

        p.end()
        return QIcon(pix)

    @staticmethod
    def icon_send(color: str = None) -> QIcon:
        pix, p = AuraIconFactory._base()
        col = QColor(color or "#a855f7")
        p.setBrush(QBrush(col))
        p.setPen(Qt.PenStyle.NoPen)
        path = QPainterPath()
        path.moveTo(4.5, 4.5)
        path.lineTo(21.5, 12.5)
        path.lineTo(4.5, 20.5)
        path.lineTo(8.5, 12.5)
        path.closeSubpath()
        p.drawPath(path)
        p.end()
        return QIcon(pix)


def _wrap_icon_methods():
    for attr in dir(AuraIconFactory):
        if attr.startswith("icon_") and attr != "icon_app":
            orig = getattr(AuraIconFactory, attr)
            if callable(orig):
                def make_cached(fn, name):
                    def wrapper(*args, **kwargs):
                        cache = AuraIconFactory._icon_cache
                        if not args and not kwargs:
                            key = name
                        else:
                            key = (name, args, tuple(sorted(kwargs.items())))
                        if key not in cache:
                            try:
                                cache[key] = fn(*args, **kwargs)
                            except TypeError:
                                cache[key] = fn()
                        return cache[key]
                    return wrapper
                setattr(AuraIconFactory, attr, staticmethod(make_cached(orig, attr)))

_wrap_icon_methods()
# Klasik ikon seçeneği: Fabrikanın ilk çizimleri olduğu gibi kullanılır
_saved_icon_style = QSettings("AuraPDF", "PDFViewer").value("icon_style", "modern", type=str)
if _saved_icon_style != "classic":
    install_glyph_icons(AuraIconFactory)
    set_icon_set(_saved_icon_style)

# AuraPDF Marka İsimlendirmesi ile Geriye Dönük Uyumluluk Takma Adı (Alias)
