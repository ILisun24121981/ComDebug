# === ФАЙЛ: app/views/structures_display/widgets.py (ЧАСТЬ 1 ИЗ 2) ===
from PyQt6.QtWidgets import QLabel, QWidget, QFrame, QVBoxLayout
from PyQt6.QtGui import QFontMetrics, QPainter, QCursor, QColor
from PyQt6.QtCore import Qt, pyqtSignal, QSize


class DraggableCardTitleLabel(QLabel):
    """Кликабельный заголовок карточки, позволяющий менять порядок карточек перетаскиванием мышью."""
    drag_started = pyqtSignal(int)
    drag_moved = pyqtSignal(int)
    drag_finished = pyqtSignal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("Зажмите левую кнопку мыши и потяните влево/вправо, чтобы переставить карточку")
        self._dragging = False

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(event.globalPosition().toPoint().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.drag_moved.emit(event.globalPosition().toPoint().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.drag_finished.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class ValueCellLabel(QLabel):
    """Ячейка значения параметра с поддержкой переноса строк (\n) и выделения мышью."""

    def __init__(self, text: str = "—", is_current: bool = True, parent=None):
        super().__init__(text, parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        if is_current:
            self.setStyleSheet(
                "border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF; "
                "color: #0000FF; font-family: monospace; font-size: 11px; padding: 1px 2px;"
            )
        else:
            self.setStyleSheet(
                "border: 1px solid #DCDCDC; border-radius: 1px; background-color: #F2F4F7; "
                "color: #555555; font-family: monospace; font-size: 11px; padding: 1px 2px;"
            )


class VerticalLabel(QLabel):
    """Вертикальная кликабельная метка, сжатая по высоте ровно под длину текста."""
    clicked = pyqtSignal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _text_length_px(self) -> int:
        fm = QFontMetrics(self.font())
        return fm.horizontalAdvance(self.text()) + 12

    def sizeHint(self) -> QSize:
        return QSize(24, self._text_length_px())

    def minimumSizeHint(self) -> QSize:
        return QSize(24, self._text_length_px())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.setFont(self.font())
        painter.translate(0, self.height())
        painter.rotate(-90)
        painter.drawText(0, 0, self.height(), self.width(), Qt.AlignmentFlag.AlignCenter, self.text())
        painter.end()


class CardResizeGrip(QWidget):
    """Правая граница карточки для ручного изменения ширины карточки и столбцов мышью."""
    resized = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(5)
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setToolTip("Потяните влево/вправо для изменения ширины карточки и столбцов")
        self._dragging = False
        self._start_x = 0

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._start_x = event.globalPosition().toPoint().x()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            curr_x = event.globalPosition().toPoint().x()
            delta = curr_x - self._start_x
            if delta != 0:
                self._start_x = curr_x
                self.resized.emit(delta)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
        super().mouseReleaseEvent(event)


class RepeatTextResizeGrip(QFrame):
    """Нижняя граница текстового лога для ручного изменения высоты мышью при появлении скролла."""
    resized = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip("Потяните вверх/вниз для изменения высоты текстового поля")
        self.setStyleSheet("""
            RepeatTextResizeGrip {
                background-color: #E6F2F7;
                border: 1px solid #B0C4CE;
                border-top: none;
                border-bottom-left-radius: 2px;
                border-bottom-right-radius: 2px;
            }
            RepeatTextResizeGrip:hover {
                background-color: #C7E2EE;
                border-color: #1D6477;
            }
        """)
        self._dragging = False
        self._start_y = 0

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._start_y = event.globalPosition().toPoint().y()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            curr_y = event.globalPosition().toPoint().y()
            delta = curr_y - self._start_y
            if delta != 0:
                self._start_y = curr_y
                self.resized.emit(delta)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
        super().mouseReleaseEvent(event)
# === ФАЙЛ: app/views/structures_display/widgets.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
class DescriptionTooltipPopup(QFrame):
    """Всплывающая подсказка с тонкой равномерной рамкой 1px по всему периметру."""
    _instance = None

    def __init__(self):
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setObjectName("DescTooltipFrame")
        self.setStyleSheet("""
            QFrame#DescTooltipFrame {
                background-color: #FFFFF8;
                border: 1px solid #1D6477;
            }
            QLabel {
                background-color: transparent;
                border: none;
                color: #1A1A1A;
                font-family: "Segoe UI", sans-serif;
                font-size: 11px;
                font-weight: normal;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(0)

        self.text_label = QLabel(self)
        self.text_label.setTextFormat(Qt.TextFormat.PlainText)
        self.text_label.setWordWrap(True)
        self.text_label.setMaximumWidth(340)
        layout.addWidget(self.text_label)

    @classmethod
    def show_tooltip(cls, cursor_pos, text: str):
        if cls._instance is None:
            cls._instance = cls()
        popup = cls._instance
        if popup.text_label.text() != text:
            popup.text_label.setText(text)
            fm = popup.text_label.fontMetrics()
            lines = text.splitlines() or [text]
            max_line_w = max(fm.horizontalAdvance(line) for line in lines)
            target_lbl_w = min(340, max(10, max_line_w + 6))
            rect = fm.boundingRect(
                0, 0, target_lbl_w, 10000,
                Qt.TextFlag.TextWordWrap, text
            )
            target_lbl_h = max(fm.lineSpacing() * len(lines), rect.height()) + 2
            popup.text_label.setFixedSize(target_lbl_w, target_lbl_h)
            popup.setFixedSize(target_lbl_w + 16, target_lbl_h + 10)

        x = cursor_pos.x() + 16
        y = cursor_pos.y() - 4

        screen = popup.screen()
        if screen is not None:
            avail = screen.availableGeometry()
            if x + popup.width() > avail.right():
                x = max(avail.left(), cursor_pos.x() - popup.width() - 12)
            if y + popup.height() > avail.bottom():
                y = max(avail.top(), avail.bottom() - popup.height())

        popup.move(x, y)
        if not popup.isVisible():
            popup.show()

    @classmethod
    def hide_tooltip(cls):
        if cls._instance is not None:
            cls._instance.hide()


class ParamDescriptionLabel(QLabel):
    """Метка названия параметра с индикатором ⓘ, подсказкой справа от мыши и цветом фона."""

    def __init__(self, text: str, description: str = "", is_bit: bool = False, parent=None):
        self._base_text = str(text or "")
        self._description = ""
        self._is_bit = bool(is_bit)
        super().__init__(self._base_text, parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.set_description(description)
        self.apply_background_color("")

    def set_description(self, description: str):
        """Динамически обновляет текст всплывающей подсказки и значок ⓘ."""
        new_desc = str(description or "").strip()
        target_text = f"{self._base_text} ⓘ" if new_desc else self._base_text
        if new_desc == self._description and self.text() == target_text:
            return
        self._description = new_desc
        self.setText(target_text)
        self.setMouseTracking(bool(self._description))

    def apply_background_color(self, color_str: str):
        """Устанавливает цвет фона названия (если задан) с единым выравниванием текста."""
        clean_color = str(color_str or "").strip()
        qcolor = QColor(clean_color) if clean_color else QColor()

        if clean_color and qcolor.isValid():
            luminance = 0.299 * qcolor.red() + 0.587 * qcolor.green() + 0.114 * qcolor.blue()
            text_color = "#111111" if luminance > 145 else "#FFFFFF"
            weight = "normal" if self._is_bit else "bold"
            self.setStyleSheet(
                f"background-color: {clean_color}; color: {text_color}; "
                f"font-weight: {weight}; font-size: 11px; border-radius: 2px; padding: 1px 3px;"
            )
        else:
            if self._is_bit:
                self.setStyleSheet(
                    "background-color: transparent; color: #1D6477; font-weight: normal; "
                    "font-size: 11px; padding: 1px 3px;"
                )
            else:
                self.setStyleSheet(
                    "background-color: transparent; color: #444444; font-weight: bold; "
                    "font-size: 11px; padding: 1px 3px;"
                )

    def enterEvent(self, event):
        if self._description:
            DescriptionTooltipPopup.show_tooltip(QCursor.pos(), self._description)
        super().enterEvent(event)

    def mouseMoveEvent(self, event):
        if self._description:
            DescriptionTooltipPopup.show_tooltip(QCursor.pos(), self._description)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._description:
            DescriptionTooltipPopup.hide_tooltip()
        super().leaveEvent(event)
