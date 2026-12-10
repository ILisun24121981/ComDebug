# === ФАЙЛ: app/views/AppStyle.py (ЦЕЛИКОМ) ===
from PyQt6.QtWidgets import QProxyStyle, QStyle, QStyleOption
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath
from PyQt6.QtCore import Qt, QRectF


class AppProxyStyle(QProxyStyle):
    """Единый стиль приложения: рисует четкую галочку #1D6477 внутри всех QCheckBox."""

    def __init__(self, base_style_name: str = "Fusion"):
        super().__init__(base_style_name)
        self._accent_color = QColor("#1D6477")
        self._bg_checked = QColor("#E6F2F7")
        self._border_unchecked = QColor("#777777")

    def drawPrimitive(self, element: QStyle.PrimitiveElement, option: QStyleOption, painter: QPainter, widget=None):
        if element == QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            rect = QRectF(option.rect).adjusted(1.5, 1.5, -1.5, -1.5)
            is_checked = bool(option.state & QStyle.StateFlag.State_On)
            is_hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
            is_enabled = bool(option.state & QStyle.StateFlag.State_Enabled)

            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            # Фон и рамка квадрата чекбокса
            if not is_enabled:
                bg_color = QColor("#F0F0F0")
                border_color = QColor("#BBBBBB")
            elif is_checked:
                bg_color = self._bg_checked
                border_color = self._accent_color
            else:
                bg_color = QColor("#FFFFFF")
                border_color = self._accent_color if is_hovered else self._border_unchecked

            painter.setBrush(bg_color)
            painter.setPen(QPen(border_color, 1.2))
            painter.drawRoundedRect(rect, 2.0, 2.0)

            # Отрисовка самой галочки внутри
            if is_checked:
                tick_color = self._accent_color if is_enabled else QColor("#999999")
                pen = QPen(tick_color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)

                path = QPainterPath()
                path.moveTo(rect.left() + rect.width() * 0.22, rect.top() + rect.height() * 0.52)
                path.lineTo(rect.left() + rect.width() * 0.43, rect.top() + rect.height() * 0.74)
                path.lineTo(rect.left() + rect.width() * 0.78, rect.top() + rect.height() * 0.28)
                painter.drawPath(path)

            painter.restore()
            return

        super().drawPrimitive(element, option, painter, widget)
