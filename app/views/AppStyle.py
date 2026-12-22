# === ФАЙЛ: app/views/AppStyle.py (ЧАСТЬ 1 ИЗ 1 — ЦЕЛИКОМ) ===
from PyQt6.QtWidgets import QProxyStyle, QStyle, QStyleOption
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath
from PyQt6.QtCore import Qt, QRectF


class AppProxyStyle(QProxyStyle):
    """Оборачивает стандартный системный стиль, меняя только отрисовку галочки QCheckBox."""

    def __init__(self):
        super().__init__()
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


INDUSTRIAL_PANEL_STYLE = '\nQFrame#industrialPanel { background: #f5f7fa; border: 1px solid #bdc8d5; border-radius: 4px; }\nQLabel { border: none; background: transparent; color: #24364b; }\nQPushButton, QToolButton { background: #e8edf3; border: 1px solid #aebdcd; border-radius: 4px; color: #23384e; padding: 2px 6px; }\nQPushButton:hover, QToolButton:hover { background: #dce8f5; border-color: #6386ad; }\nQPushButton:pressed, QToolButton:pressed, QToolButton:checked { background: #c9dcef; border-color: #50769d; }\nQPushButton:disabled, QToolButton:disabled { background: #edf0f3; color: #929ca8; border-color: #d4dbe3; }\nQPushButton:focus, QToolButton:focus, QLineEdit:focus, QComboBox:focus { border: 1px solid #3975b3; }\nQLineEdit, QComboBox { background: white; border: 1px solid #aebdcd; border-radius: 4px; color: #172b40; padding-left: 5px; }\nQLineEdit:disabled, QComboBox:disabled { background: #e9edf2; color: #7a8795; }\nQRadioButton { background: transparent; color: #24364b; spacing: 5px; }\nQTableView { selection-background-color: #d6e7fa; selection-color: #172b40; }\n'
PRIMARY_BUTTON_STYLE = "background-color: #326ba6; color: white; font-weight: bold; border: 1px solid #285a90;"

# Explicit indicators avoid platform-dependent checked rendering under QSS.
INDUSTRIAL_PANEL_STYLE += """
QRadioButton::indicator { width: 15px; height: 15px; border: 1px solid #8996a3; border-radius: 8px; background: white; }
QRadioButton::indicator:checked { border: 4px solid #326ba6; background: white; width: 9px; height: 9px; border-radius: 8px; }
QRadioButton::indicator:disabled { border-color: #b6bec7; background: #edf0f3; }
QRadioButton::indicator:checked:disabled { border-color: #8494a5; }
"""

def polling_button_style(background, foreground, hover):
    return f"""
    QPushButton, QToolButton {{ background: {background}; border: 1px solid {foreground}; border-radius: 4px; padding: 0px; }}
    QPushButton:hover, QToolButton:hover {{ background: {hover}; }}
    QPushButton:pressed, QToolButton:pressed {{ background: {hover}; border: 2px solid {foreground}; }}
    QPushButton:disabled, QToolButton:disabled {{ background: #e6e9ed; border: 1px solid #cdd3da; }}
    """

# Shared logical-pixel geometry for main-window controls.
CONTROL_HEIGHT = 32
HEADER_HEIGHT = 24
