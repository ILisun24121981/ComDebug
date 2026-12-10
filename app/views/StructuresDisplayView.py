# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 1 ИЗ 16) ===
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QMenu, QWidgetAction, QCheckBox,
    QLabel, QLineEdit, QScrollArea, QWidget, QFrame, QPushButton, QRadioButton,
    QButtonGroup, QSizePolicy
)
from PyQt6.QtGui import QFont, QFontMetrics, QPainter, QCursor, QColor
from PyQt6.QtCore import Qt, pyqtSlot, pyqtSignal, QSize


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
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 2 ИЗ 16) ===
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

        self.text_label = QLabel()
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
            popup.adjustSize()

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
                f"font-weight: {weight}; font-size: 11px; border-radius: 2px; padding-left: 3px; padding-right: 3px;"
            )
        else:
            if self._is_bit:
                self.setStyleSheet(
                    "background-color: transparent; color: #1D6477; font-weight: normal; "
                    "font-size: 11px; padding-left: 3px; padding-right: 3px;"
                )
            else:
                self.setStyleSheet(
                    "background-color: transparent; color: #444444; font-weight: bold; "
                    "font-size: 11px; padding-left: 3px; padding-right: 3px;"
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
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 3 ИЗ 16) ===
class StructuresDisplayView(QDialog):
    """
    Визуальный монитор декомпозиции данных (MVC View).
    Поддерживает 'all_data', 'sync_history', индивидуальные форматы в TopBar,
    описания 'description', подсветку названий 'color' и 'colors', левую док-панель и прокрутку истории.
    """

    MIN_CARD_WIDTH = 220
    COLLAPSED_CARD_WIDTH = 34
    MIN_LABEL_WIDTH = 85
    MIN_VAL_WIDTH = 60
    CARD_MARGINS_WIDTH = 22
    GRID_SPACING = 4

    def __init__(
            self,
            active_mappings: dict,
            view_definitions: dict,
            is_unsaved: bool = False,
            parent=None,
            all_structures: dict = None
    ):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setWindowTitle("Монитор декомпозиции структур данных")

        self.view_definitions = view_definitions
        self.all_structures = all_structures or {}
        self.history_model = None

        self.topbar_registry = {}
        self.cards_registry = {}
        self._ordered_cards = []

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        self.topbar_frame = QFrame()
        self.topbar_frame.setStyleSheet("""
            QFrame { border: 1px solid #1D6477; border-radius: 4px; background-color: #E6F2F7; }
            QLabel { border: none; background: transparent; color: #123E4A; font-size: 12px; font-weight: bold; }
        """)
        self.topbar_layout = QHBoxLayout(self.topbar_frame)
        self.topbar_layout.setContentsMargins(10, 6, 10, 6)
        self.topbar_layout.setSpacing(18)
        self.topbar_frame.setVisible(False)
        main_layout.addWidget(self.topbar_frame)

        workspace_widget = QWidget()
        workspace_layout = QHBoxLayout(workspace_widget)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(8)

        self.collapsed_dock = QWidget()
        self.collapsed_dock.setStyleSheet("background: transparent;")
        self.collapsed_dock_layout = QGridLayout(self.collapsed_dock)
        self.collapsed_dock_layout.setContentsMargins(0, 5, 0, 5)
        self.collapsed_dock_layout.setSpacing(6)
        self.collapsed_dock_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.collapsed_dock.setVisible(False)
        workspace_layout.addWidget(self.collapsed_dock)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: none; background-color: #EAEAEA;")

        self.scroll_content_widget = QWidget()
        self.horizontal_layout = QHBoxLayout(self.scroll_content_widget)
        self.horizontal_layout.setContentsMargins(5, 5, 5, 5)
        self.horizontal_layout.setSpacing(12)
        self.horizontal_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        self._build_all_views(active_mappings, view_definitions)

        self.scroll_area.setWidget(self.scroll_content_widget)
        workspace_layout.addWidget(self.scroll_area, stretch=1)
        main_layout.addWidget(workspace_widget, stretch=1)

        self.unsaved_label = QLabel("Данный шаблон отображения не сохранен")
        self.unsaved_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.unsaved_label.setStyleSheet("color: #D9534F; font-weight: bold; font-size: 12px; padding: 2px;")
        self.unsaved_label.setVisible(is_unsaved)
        main_layout.addWidget(self.unsaved_label)

        self._adjust_window_size()
        self._relayout_cards()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_cards()

    def closeEvent(self, event):
        DescriptionTooltipPopup.hide_tooltip()
        super().closeEvent(event)

    def set_history_model(self, history_model):
        self.history_model = history_model
        for view_name, cards_list in self.cards_registry.items():
            for card_ui in cards_list:
                self._render_card_values(view_name, card_ui)

    def mark_as_saved(self):
        """Скрывает предупреждение о несохранённом шаблоне после сохранения конфигурации."""
        if hasattr(self, "unsaved_label"):
            self.unsaved_label.setVisible(False)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 4 ИЗ 16) ===
    def _create_card_frame(
        self,
        title_text: str,
        on_collapse_toggled,
        on_menu_requested,
        on_manual_resized
    ) -> tuple[QFrame, QLabel, dict]:
        btn_style = (
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 11px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )

        frame = QFrame()
        frame.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        frame.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
        """)

        outer_layout = QHBoxLayout(frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        content_container = QWidget()
        content_container.setStyleSheet("border: none; background: transparent;")
        frame_layout = QVBoxLayout(content_container)
        frame_layout.setContentsMargins(4, 6, 4, 6)
        frame_layout.setSpacing(4)

        header_widget = QWidget()
        header_widget.setStyleSheet("border: none; background: transparent;")
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)

        btn_collapse = QPushButton("◀")
        btn_collapse.setFixedSize(22, 22)
        btn_collapse.setToolTip("Свернуть карточку в левую панель")
        btn_collapse.setStyleSheet(btn_style)
        header_layout.addWidget(btn_collapse)

        btn_menu = QPushButton("⋮")
        btn_menu.setFixedSize(22, 22)
        btn_menu.setToolTip("Настройки отображения карточки")
        btn_menu.setStyleSheet(
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 14px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )
        header_layout.addWidget(btn_menu)

        title_lbl = QLabel(title_text)
        title_lbl.setStyleSheet("color: #1D6477; font-size: 12px; font-weight: bold;")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(title_lbl, stretch=1)

        frame_layout.addWidget(header_widget)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        line.setStyleSheet("color: #DDDDDD; margin-bottom: 2px;")
        frame_layout.addWidget(line)

        body_row = QWidget()
        body_row.setStyleSheet("border: none; background: transparent;")
        body_hbox = QHBoxLayout(body_row)
        body_hbox.setContentsMargins(0, 0, 0, 0)
        body_hbox.setSpacing(4)
        body_hbox.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        fixed_widget = QWidget()
        fixed_widget.setStyleSheet("border: none; background: transparent;")
        fixed_grid = QGridLayout(fixed_widget)
        fixed_grid.setContentsMargins(0, 0, 0, 0)
        fixed_grid.setSpacing(4)
        body_hbox.addWidget(fixed_widget, 0, Qt.AlignmentFlag.AlignTop)

        hist_scroll = QScrollArea()
        hist_scroll.setWidgetResizable(False)
        hist_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        hist_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        hist_scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:horizontal { height: 8px; background: #EAEAEA; border-radius: 3px; }
            QScrollBar::handle:horizontal { background: #B0C4CE; border-radius: 3px; min-width: 20px; }
            QScrollBar::handle:horizontal:hover { background: #1D6477; }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
        """)

        hist_widget = QWidget()
        hist_widget.setStyleSheet("border: none; background: transparent;")
        hist_grid = QGridLayout(hist_widget)
        hist_grid.setContentsMargins(0, 0, 0, 0)
        hist_grid.setSpacing(4)
        hist_scroll.setWidget(hist_widget)

        body_hbox.addWidget(hist_scroll, 1, Qt.AlignmentFlag.AlignTop)
        frame_layout.addWidget(body_row)
        frame_layout.addStretch()

        outer_layout.addWidget(content_container, stretch=1)

        resize_grip = CardResizeGrip(frame)
        resize_grip.resized.connect(on_manual_resized)
        outer_layout.addWidget(resize_grip)

        collapsed_tab = QFrame()
        collapsed_tab.setFixedWidth(self.COLLAPSED_CARD_WIDTH)
        collapsed_tab.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        collapsed_tab.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; background: transparent; color: #1D6477; font-size: 12px; font-weight: bold; }
        """)
        tab_layout = QVBoxLayout(collapsed_tab)
        tab_layout.setContentsMargins(3, 5, 3, 6)
        tab_layout.setSpacing(4)

        btn_expand = QPushButton("▶")
        btn_expand.setFixedSize(26, 22)
        btn_expand.setToolTip("Развернуть карточку")
        btn_expand.setStyleSheet(btn_style)
        tab_layout.addWidget(btn_expand, alignment=Qt.AlignmentFlag.AlignHCenter)

        vert_title_lbl = VerticalLabel(title_text)
        vert_title_lbl.setFixedWidth(26)
        vert_title_lbl.setToolTip("Нажмите, чтобы развернуть карточку")
        vert_title_lbl.clicked.connect(on_collapse_toggled)
        tab_layout.addWidget(vert_title_lbl, alignment=Qt.AlignmentFlag.AlignHCenter)

        collapsed_tab.adjustSize()
        collapsed_tab.setFixedHeight(collapsed_tab.sizeHint().height())

        ui_refs = {
            "collapsed_tab": collapsed_tab,
            "resize_grip": resize_grip,
            "fixed_widget": fixed_widget,
            "fixed_grid": fixed_grid,
            "hist_grid": hist_grid,
            "hist_scroll": hist_scroll,
            "hist_widget": hist_widget
        }
        btn_collapse.clicked.connect(on_collapse_toggled)
        btn_expand.clicked.connect(on_collapse_toggled)
        btn_menu.clicked.connect(lambda checked=False: on_menu_requested(btn_menu))

        return frame, title_lbl, ui_refs

    @staticmethod
    def _is_sync_history_relevant(card_meta: dict) -> bool:
        """Чекбокс 'Синхронно' актуален только для карточек, сохраняющих строки разных веток/пакетов."""
        return bool(
            card_meta.get("persistent", False)
            or card_meta.get("all_data", False)
            or card_meta.get("keep_rows", False)
        )
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 5 ИЗ 16) ===
    def _open_card_settings_menu(self, view_name: str, card_idx: int, anchor_btn: QPushButton):
        cards_list = self.cards_registry.get(view_name, [])
        if not (0 <= card_idx < len(cards_list)):
            return
        card_ui = cards_list[card_idx]

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                border: 1px solid #999999;
                padding: 4px;
                font-size: 11px;
                color: #000000;
            }
            QMenu::item {
                padding: 5px 14px;
                border-radius: 2px;
                color: #000000;
            }
            QMenu::item:selected {
                background-color: #E6F2F7;
                color: #123E4A;
            }
            QMenu::separator {
                height: 1px;
                background: #DDDDDD;
                margin: 4px 4px;
            }
        """)

        fmt_widget = QWidget(menu)
        fmt_layout = QHBoxLayout(fmt_widget)
        fmt_layout.setContentsMargins(10, 4, 6, 4)
        fmt_layout.setSpacing(6)

        lbl_fmt = QLabel("Формат:")
        lbl_fmt.setStyleSheet("color: #000000; font-size: 11px; font-weight: bold;")
        fmt_layout.addWidget(lbl_fmt)

        rb_dec = QRadioButton("Dec")
        rb_hex = QRadioButton("Hex")
        rb_bin = QRadioButton("Bin")

        rb_style = """
            QRadioButton { color: #000000; font-size: 11px; font-weight: normal; background: transparent; }
            QRadioButton::indicator { width: 12px; height: 12px; border: 1px solid #777777; border-radius: 7px; background-color: #FFFFFF; }
            QRadioButton::indicator:checked { border: 2px solid #1D6477; background-color: #E6F2F7; width: 8px; height: 8px; padding: 2px; border-radius: 7px; }
        """
        for rb in (rb_dec, rb_hex, rb_bin):
            rb.setStyleSheet(rb_style)

        curr_fmt = card_ui.get("format", "dec")
        rb_dec.setChecked(curr_fmt == "dec")
        rb_hex.setChecked(curr_fmt == "hex")
        rb_bin.setChecked(curr_fmt == "bin")

        fmt_group = QButtonGroup(fmt_widget)
        fmt_group.addButton(rb_dec)
        fmt_group.addButton(rb_hex)
        fmt_group.addButton(rb_bin)

        rb_dec.toggled.connect(
            lambda ch: self._handle_card_format_toggle(view_name, card_idx, "dec") if ch else None)
        rb_hex.toggled.connect(
            lambda ch: self._handle_card_format_toggle(view_name, card_idx, "hex") if ch else None)
        rb_bin.toggled.connect(
            lambda ch: self._handle_card_format_toggle(view_name, card_idx, "bin") if ch else None)

        fmt_layout.addWidget(rb_dec)
        fmt_layout.addWidget(rb_hex)
        fmt_layout.addWidget(rb_bin)
        fmt_layout.addSpacing(8)

        btn_close_menu = QPushButton("✕")
        btn_close_menu.setFixedSize(18, 18)
        btn_close_menu.setToolTip("Закрыть настройки")
        btn_close_menu.setStyleSheet(
            "QPushButton { border: 1px solid #CCCCCC; border-radius: 2px; background-color: #F5F5F5; "
            "color: #555555; font-weight: bold; font-size: 10px; padding: 0px; }"
            "QPushButton:hover { background-color: #FDECEA; border-color: #D9534F; color: #D9534F; }"
        )
        btn_close_menu.clicked.connect(menu.close)
        fmt_layout.addWidget(btn_close_menu)

        fmt_action = QWidgetAction(menu)
        fmt_action.setDefaultWidget(fmt_widget)
        menu.addAction(fmt_action)

        menu.addSeparator()

        hist_widget = QWidget(menu)
        hist_vbox = QVBoxLayout(hist_widget)
        hist_vbox.setContentsMargins(10, 4, 10, 4)
        hist_vbox.setSpacing(6)

        depth_row = QHBoxLayout()
        depth_row.setContentsMargins(0, 0, 0, 0)
        depth_row.setSpacing(2)

        lbl_d = QLabel("История:")
        lbl_d.setStyleSheet("color: #000000; font-size: 11px; font-weight: bold;")
        depth_row.addWidget(lbl_d)

        curr_d = [card_ui.get("history_depth", 1)]
        step_btn_style = (
            "QPushButton { border: 1px solid #999999; border-radius: 2px; background-color: #EAEAEA; "
            "color: #000000; font-weight: bold; font-size: 12px; padding: 0px; }"
            "QPushButton:hover { background-color: #D8E8EE; border-color: #1D6477; }"
        )

        btn_m = QPushButton("−")
        btn_m.setFixedSize(20, 20)
        btn_m.setStyleSheet(step_btn_style)

        lbl_d_val = QLabel(str(curr_d[0]))
        lbl_d_val.setFixedSize(24, 20)
        lbl_d_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_d_val.setStyleSheet(
            "border: 1px solid #999999; border-radius: 2px; background-color: #FFFFFF; "
            "color: #000000; font-family: monospace; font-size: 11px; font-weight: bold;"
        )

        btn_p = QPushButton("+")
        btn_p.setFixedSize(20, 20)
        btn_p.setStyleSheet(step_btn_style)

        def step_depth(delta: int):
            nv = max(1, min(20, curr_d[0] + delta))
            if nv != curr_d[0]:
                curr_d[0] = nv
                lbl_d_val.setText(str(nv))
                self._handle_card_depth_changed(view_name, card_idx, nv)

        btn_m.clicked.connect(lambda: step_depth(-1))
        btn_p.clicked.connect(lambda: step_depth(1))

        depth_row.addWidget(btn_m)
        depth_row.addWidget(lbl_d_val)
        depth_row.addWidget(btn_p)
        depth_row.addSpacing(8)

        btn_clear_hist = QPushButton("Очистить")
        btn_clear_hist.setFixedHeight(20)
        btn_clear_hist.setToolTip("Очистить накопленную историю значений этой карточки")
        btn_clear_hist.setStyleSheet(
            "QPushButton { border: 1px solid #D43F3A; border-radius: 2px; background-color: #FDECEA; "
            "color: #B52B27; font-size: 11px; font-weight: bold; padding: 0px 8px; }"
            "QPushButton:hover { background-color: #F9D6D3; }"
        )
        btn_clear_hist.clicked.connect(lambda: self._handle_card_clear_history(view_name, card_idx))
        depth_row.addWidget(btn_clear_hist)

        depth_row.addStretch()
        hist_vbox.addLayout(depth_row)

        if self._is_sync_history_relevant(card_ui["meta"]):
            chk_sync = QCheckBox("Синхронно")
            chk_sync.setChecked(bool(card_ui.get("sync_history", False)))
            chk_sync.setStyleSheet("""
                QCheckBox { color: #000000; font-size: 11px; font-weight: normal; spacing: 6px; }
                QCheckBox::indicator { width: 13px; height: 13px; border: 1px solid #777777; border-radius: 2px; background-color: #FFFFFF; }
                QCheckBox::indicator:checked { background-color: #1D6477; border-color: #1D6477; }
            """)
            chk_sync.toggled.connect(
                lambda checked: self._handle_card_sync_history_toggle(view_name, card_idx, checked)
            )
            hist_vbox.addWidget(chk_sync)

        hist_action = QWidgetAction(menu)
        hist_action.setDefaultWidget(hist_widget)
        menu.addAction(hist_action)

        menu.addSeparator()

        act_reset_w = menu.addAction("Автоширина столбцов")
        act_reset_w.triggered.connect(lambda: self._reset_card_manual_width(card_ui))

        pos = anchor_btn.mapToGlobal(anchor_btn.rect().bottomLeft())
        menu.exec(pos)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 6 ИЗ 16) ===
    @staticmethod
    def _clear_card_grids(card_ui: dict):
        ui = card_ui["ui_refs"]
        for grid in (ui["fixed_grid"], ui["hist_grid"]):
            while grid.count():
                item = grid.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.setParent(None)
                    widget.deleteLater()

    def _estimate_max_text_for_row(self, r_info: dict, fmt_type: str) -> str:
        f_type = r_info.get("type", "uint32_t")
        v_map = r_info.get("values_map", {})
        candidates = [self._format_value(0, f_type, fmt_type, {})]
        if fmt_type == "dec" and isinstance(v_map, dict):
            for k, label_txt in v_map.items():
                candidates.append(f"{k} ({label_txt})")
        return max(candidates, key=len)

    def _reset_card_manual_width(self, card_ui: dict):
        card_ui["manual_card_width"] = None
        card_ui["max_seen_lbl_w"] = self.MIN_LABEL_WIDTH
        card_ui["max_seen_val_w"] = self.MIN_VAL_WIDTH
        self._recalculate_card_widths(card_ui)

    def _handle_card_manual_resize(self, view_name: str, card_idx: int, delta_px: int):
        cards_list = self.cards_registry.get(view_name, [])
        if not (0 <= card_idx < len(cards_list)):
            return
        card_ui = cards_list[card_idx]
        if card_ui.get("collapsed", False):
            return

        curr_w = card_ui["frame"].width()
        min_allowed_w = max(
            180,
            card_ui.get("max_seen_lbl_w", self.MIN_LABEL_WIDTH)
            + card_ui.get("max_seen_val_w", self.MIN_VAL_WIDTH)
            + self.CARD_MARGINS_WIDTH + 10
        )
        new_w = max(min_allowed_w, curr_w + delta_px)
        card_ui["manual_card_width"] = new_w
        self._recalculate_card_widths(card_ui)

    def _recalculate_card_widths(self, card_ui: dict) -> bool:
        frame = card_ui["frame"]
        ui = card_ui["ui_refs"]
        depth = max(1, int(card_ui.get("history_depth", 1)))
        hist_cols = max(0, depth - 1)
        fmt_type = card_ui.get("format", "dec")
        sync_history = bool(card_ui.get("sync_history", False))
        lbl_widgets = card_ui.get("label_widgets", [])
        inputs_map = card_ui.get("inputs", {})
        last_rows = card_ui.get("last_rows", [])

        lbl_metrics = QFontMetrics(QFont("Segoe UI", 9, QFont.Weight.Bold))
        val_metrics = QFontMetrics(QFont("monospace", 9))

        max_lbl_w = max(self.MIN_LABEL_WIDTH, card_ui.get("max_seen_lbl_w", self.MIN_LABEL_WIDTH))
        if depth > 1:
            max_lbl_w = max(max_lbl_w, lbl_metrics.horizontalAdvance("Параметр") + 10)
        for lbl in lbl_widgets:
            max_lbl_w = max(max_lbl_w, lbl_metrics.horizontalAdvance(lbl.text()) + 14)
        card_ui["max_seen_lbl_w"] = max_lbl_w

        max_val_w = max(self.MIN_VAL_WIDTH, card_ui.get("max_seen_val_w", self.MIN_VAL_WIDTH))
        for col_idx in range(depth):
            if col_idx == 0:
                hdr_txt = "Тек."
            elif sync_history:
                hdr_txt = "0" if col_idx == 1 else f"-{col_idx - 1}"
            else:
                hdr_txt = f"-{col_idx}"
            max_val_w = max(max_val_w, lbl_metrics.horizontalAdvance(hdr_txt) + 12)
        for edits_list in inputs_map.values():
            for edit in edits_list:
                max_val_w = max(max_val_w, val_metrics.horizontalAdvance(edit.text()) + 14)
        for r_info in last_rows:
            worst_str = self._estimate_max_text_for_row(r_info, fmt_type)
            max_val_w = max(max_val_w, val_metrics.horizontalAdvance(worst_str) + 14)
        card_ui["max_seen_val_w"] = max_val_w

        for lbl in lbl_widgets:
            lbl.setFixedWidth(max_lbl_w)

        title_min_w = lbl_metrics.horizontalAdvance(card_ui["title_lbl"].text()) + 76
        fixed_part_w = max_lbl_w + self.GRID_SPACING + max_val_w
        hist_content_w = hist_cols * max_val_w + max(0, hist_cols - 1) * self.GRID_SPACING
        total_grid_w = fixed_part_w + (self.GRID_SPACING + hist_content_w if hist_cols > 0 else 0)
        auto_card_w = max(self.MIN_CARD_WIDTH, title_min_w, total_grid_w + self.CARD_MARGINS_WIDTH)

        manual_w = card_ui.get("manual_card_width")
        new_card_w = manual_w if manual_w is not None else auto_card_w

        if hist_cols == 0 or not last_rows:
            ui["hist_scroll"].setVisible(False)
            curr_col_w = max(max_val_w, new_card_w - max_lbl_w - self.GRID_SPACING - self.CARD_MARGINS_WIDTH)
            for edits_list in inputs_map.values():
                if edits_list:
                    edits_list[0].setFixedWidth(curr_col_w)
        else:
            avail_vals_w = max(0, new_card_w - max_lbl_w - self.GRID_SPACING - self.CARD_MARGINS_WIDTH)
            all_vals_auto_w = depth * max_val_w + (depth - 1) * self.GRID_SPACING

            if avail_vals_w >= all_vals_auto_w:
                col_w = int((avail_vals_w - (depth - 1) * self.GRID_SPACING) / depth)
                need_scrollbar = False
            else:
                col_w = max_val_w
                avail_hist_w = max(0, avail_vals_w - max_val_w - self.GRID_SPACING)
                need_scrollbar = avail_hist_w < hist_content_w

            for edits_list in inputs_map.values():
                for edit in edits_list:
                    edit.setFixedWidth(col_w)

            ui["fixed_widget"].adjustSize()
            exact_h = ui["fixed_widget"].sizeHint().height()
            exact_hist_w = hist_cols * col_w + max(0, hist_cols - 1) * self.GRID_SPACING

            ui["hist_widget"].setFixedSize(exact_hist_w, exact_h)
            ui["hist_scroll"].setFixedHeight(exact_h + (11 if need_scrollbar else 0))
            ui["hist_scroll"].setVisible(True)

        if frame.minimumWidth() != new_card_w or frame.maximumWidth() != new_card_w:
            frame.setMinimumWidth(new_card_w)
            frame.setMaximumWidth(new_card_w)
            frame.updateGeometry()
            return True
        return False
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 7 ИЗ 16) ===
    @staticmethod
    def _resolve_color_alias(raw_color: str, palette: dict = None) -> str:
        """Если raw_color — псевдоним из словаря colors, возвращает его HEX-код, иначе сам raw_color."""
        clean = str(raw_color or "").strip()
        if not clean:
            return ""
        if isinstance(palette, dict) and clean in palette:
            return str(palette[clean]).strip()
        return clean

    @staticmethod
    def _resolve_effective_row_color(r_info: dict, current_val, palette: dict = None) -> str:
        """
        Определяет итоговый цвет фона названия и разворачивает псевдонимы из словаря colors:
        1) Приоритет у цвета текущего варианта из values_colors.
        2) Если у варианта цвет не задан — используется базовый цвет поля color.
        3) Если нигде не задан — возвращается пустая строка (прозрачный фон).
        """
        val_colors = r_info.get("values_colors") or {}
        chosen = ""
        if current_val is not None and isinstance(current_val, int):
            signed_val = StructuresDisplayView._to_signed_int(current_val, r_info.get("type", "uint32_t"))
            if signed_val in val_colors and val_colors[signed_val]:
                chosen = val_colors[signed_val]
            elif current_val in val_colors and val_colors[current_val]:
                chosen = val_colors[current_val]
        if not chosen:
            chosen = str(r_info.get("color", "") or "").strip()
        return StructuresDisplayView._resolve_color_alias(chosen, palette)

    def _populate_grid_rows(
            self,
            ui_refs: dict,
            rows_meta: list[dict],
            history_depth: int = 1,
            sync_history: bool = False,
            palette: dict = None
    ) -> tuple[dict[str, list[QLineEdit]], list[QLabel], dict[str, ParamDescriptionLabel]]:
        fixed_grid = ui_refs["fixed_grid"]
        hist_grid = ui_refs["hist_grid"]
        inputs_map = {}
        label_widgets = []
        row_labels_map = {}
        depth = max(1, int(history_depth))

        if not rows_meta:
            empty_lbl = QLabel("Ожидание данных...")
            empty_lbl.setStyleSheet("color: #777777; font-style: italic; font-weight: normal;")
            fixed_grid.addWidget(empty_lbl, 0, 0)
            empty_lbl.show()
            return inputs_map, label_widgets, row_labels_map

        row_offset = 0
        if depth > 1:
            hdr_param = QLabel("Параметр")
            hdr_param.setFixedHeight(16)
            hdr_param.setStyleSheet("color: #666666; font-size: 10px; font-weight: bold;")
            fixed_grid.addWidget(hdr_param, 0, 0)
            hdr_param.show()

            hdr_curr = QLabel("Тек.")
            hdr_curr.setFixedHeight(16)
            hdr_curr.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hdr_curr.setStyleSheet("color: #1D6477; font-size: 10px; font-weight: bold;")
            fixed_grid.addWidget(hdr_curr, 0, 1)
            hdr_curr.show()

            for col_idx in range(1, depth):
                if sync_history:
                    col_title = "0" if col_idx == 1 else f"-{col_idx - 1}"
                else:
                    col_title = f"-{col_idx}"

                hdr_col = QLabel(col_title)
                hdr_col.setFixedHeight(16)
                hdr_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
                hdr_col.setStyleSheet("color: #777777; font-size: 10px; font-weight: normal;")
                hist_grid.addWidget(hdr_col, 0, col_idx - 1)
                hdr_col.show()
            row_offset = 1

        for idx, r_info in enumerate(rows_meta):
            grid_row = idx + row_offset
            row_key = r_info["row_key"]
            display_label = r_info["display_label"]
            description = r_info.get("description", "")
            is_bit = r_info.get("is_bit", False)

            lbl_name = ParamDescriptionLabel(display_label, description, is_bit=is_bit)
            lbl_name.setFixedHeight(18)
            lbl_name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            eff_color = self._resolve_effective_row_color(r_info, r_info.get("value"), palette)
            lbl_name.apply_background_color(eff_color)

            fixed_grid.addWidget(lbl_name, grid_row, 0)
            lbl_name.show()
            label_widgets.append(lbl_name)
            row_labels_map[row_key] = lbl_name

            row_edits = []
            for col_idx in range(depth):
                val_input = QLineEdit("—")
                val_input.setReadOnly(True)
                val_input.setFixedHeight(18)
                if col_idx == 0:
                    val_input.setStyleSheet(
                        "border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF; "
                        "color: #0000FF; font-family: monospace; font-size: 11px; padding-left: 2px;"
                    )
                    fixed_grid.addWidget(val_input, grid_row, 1)
                else:
                    val_input.setStyleSheet(
                        "border: 1px solid #DCDCDC; border-radius: 1px; background-color: #F2F4F7; "
                        "color: #555555; font-family: monospace; font-size: 11px; padding-left: 2px;"
                    )
                    hist_grid.addWidget(val_input, grid_row, col_idx - 1)
                val_input.show()
                row_edits.append(val_input)

            inputs_map[row_key] = row_edits

        ui_refs["fixed_widget"].show()
        ui_refs["hist_widget"].show()
        return inputs_map, label_widgets, row_labels_map
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 8 ИЗ 16) ===
    def _build_all_views(self, active_mappings: dict, view_definitions: dict):
        used_view_names = set(active_mappings.values())
        if not used_view_names:
            empty_lbl = QLabel("В текущей конфигурации отображения нет назначенных представлений View.")
            empty_lbl.setStyleSheet("color: #666666; font-style: italic; font-size: 13px;")
            self.horizontal_layout.addWidget(empty_lbl)
            return

        for view_name in sorted(used_view_names):
            if view_name not in view_definitions:
                continue

            view_meta = view_definitions[view_name]
            target_struct_name = view_meta.get("target_structure") or view_name
            self.topbar_registry[view_name] = {}
            self.cards_registry[view_name] = []

            struct_palette = {}
            if target_struct_name:
                _, _, _, struct_palette = self._collect_schema_for_structure(target_struct_name)
            combined_palette = dict(struct_palette)
            if isinstance(view_meta.get("colors"), dict):
                combined_palette.update(view_meta["colors"])

            for tb_item in view_meta.get("top_bar", []):
                if not isinstance(tb_item, dict):
                    continue
                src = str(tb_item.get("source", "")).strip()
                if not src:
                    continue
                title = str(tb_item.get("label") or src).strip()
                tb_fmt = str(tb_item.get("format", "hex")).lower().strip()
                lbl = QLabel(f"{title}: —")
                self.topbar_layout.addWidget(lbl)
                self.topbar_registry[view_name][src] = {
                    "label_widget": lbl,
                    "title": title,
                    "format": tb_fmt,
                    "info": None
                }
                self.topbar_frame.setVisible(True)

            for card_idx, card_meta in enumerate(view_meta.get("cards", [])):
                if not isinstance(card_meta, dict):
                    continue
                c_label = str(card_meta.get("label", f"Карточка #{card_idx + 1}")).strip()
                show_mode = str(card_meta.get("show_mode", "always")).lower().strip()
                is_visible_cfg = bool(card_meta.get("visible", True))
                is_collapsed_cfg = bool(card_meta.get("collapsed", False))
                is_sync_cfg = bool(card_meta.get("sync_history", False))
                hist_depth = max(1, min(20, int(card_meta.get("history_depth", 1))))

                frame, title_lbl, ui_refs = self._create_card_frame(
                    c_label.upper(),
                    lambda checked=False, v=view_name, idx=card_idx: self._handle_card_collapse_toggle(v, idx),
                    lambda btn, v=view_name, idx=card_idx: self._open_card_settings_menu(v, idx, btn),
                    lambda d_px, v=view_name, idx=card_idx: self._handle_card_manual_resize(v, idx, d_px)
                )

                initial_rows = self._build_initial_card_rows(card_meta, target_struct_name)
                inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                    ui_refs, initial_rows, hist_depth, is_sync_cfg, palette=combined_palette
                )

                is_initially_active = is_visible_cfg and (show_mode != "on_data")

                card_entry = {
                    "card_idx": card_idx,
                    "meta": card_meta,
                    "base_label": c_label,
                    "show_mode": show_mode,
                    "visible": is_visible_cfg,
                    "has_active_data": is_initially_active,
                    "collapsed": is_collapsed_cfg,
                    "sync_history": is_sync_cfg,
                    "ui_refs": ui_refs,
                    "history_depth": hist_depth,
                    "frame": frame,
                    "title_lbl": title_lbl,
                    "inputs": inputs_map,
                    "label_widgets": label_widgets,
                    "row_labels_map": row_labels_map,
                    "colors_palette": combined_palette,
                    "format": "dec",
                    "last_rows": initial_rows,
                    "max_seen_lbl_w": self.MIN_LABEL_WIDTH,
                    "max_seen_val_w": self.MIN_VAL_WIDTH,
                    "manual_card_width": None
                }
                self._recalculate_card_widths(card_entry)
                self.cards_registry[view_name].append(card_entry)
                self._ordered_cards.append(card_entry)
                self.horizontal_layout.addWidget(frame)

        if self.topbar_frame.isVisible():
            self.topbar_layout.addStretch()
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 9 ИЗ 16) ===
    def _relayout_cards(self):
        while self.collapsed_dock_layout.count():
            item = self.collapsed_dock_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

        avail_h = max(120, self.scroll_area.viewport().height() - 10)
        spacing = self.collapsed_dock_layout.spacing()

        col = 0
        row = 0
        curr_col_h = 0
        has_collapsed = False

        for card_ui in self._ordered_cards:
            frame = card_ui["frame"]
            tab = card_ui["ui_refs"]["collapsed_tab"]
            is_active = card_ui.get("visible", True) and card_ui.get("has_active_data", True)

            if not is_active:
                frame.setVisible(False)
                tab.setVisible(False)
                continue

            if card_ui.get("collapsed", False):
                frame.setVisible(False)
                tab.setVisible(True)
                tab_h = tab.height()

                if row > 0 and (curr_col_h + spacing + tab_h > avail_h):
                    col += 1
                    row = 0
                    curr_col_h = 0

                self.collapsed_dock_layout.addWidget(tab, row, col, Qt.AlignmentFlag.AlignTop)
                curr_col_h += (spacing if row > 0 else 0) + tab_h
                row += 1
                has_collapsed = True
            else:
                tab.setVisible(False)
                frame.setVisible(True)

        self.collapsed_dock.setVisible(has_collapsed)

    @staticmethod
    def _parse_values_and_colors(raw_values: dict) -> tuple[dict[int, str], dict[int, str]]:
        if not isinstance(raw_values, dict):
            return {}, {}
        v_map = {}
        c_map = {}
        for k, entry in raw_values.items():
            try:
                int_k = int(str(k).strip(), 0)
            except ValueError:
                continue
            if isinstance(entry, dict):
                if "label" in entry and entry["label"] is not None:
                    v_map[int_k] = str(entry["label"])
                c_str = str(entry.get("color", "")).strip()
                if c_str:
                    c_map[int_k] = c_str
            else:
                v_map[int_k] = str(entry)
        return v_map, c_map
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 10 ИЗ 16) ===
    def _collect_schema_for_structure(
        self,
        struct_name: str,
        visited: set = None
    ) -> tuple[list[dict], dict[str, list[dict]], dict[str, list[dict]], dict[str, str]]:
        if visited is None:
            visited = set()
        if not struct_name or struct_name in visited or struct_name not in self.all_structures:
            return [], {}, {}, {}
        visited.add(struct_name)

        meta = self.all_structures[struct_name]
        all_fields = []
        bf_by_parent = {}
        fields_by_block = {}
        palette = {}

        def _extract_bitfields(parent_name: str, bf_list: list):
            res = []
            for bf in bf_list:
                if not isinstance(bf, dict):
                    continue
                if "Variants" in bf and isinstance(bf["Variants"], dict):
                    for var_items in bf["Variants"].values():
                        if isinstance(var_items, list):
                            res.extend(_extract_bitfields(parent_name, var_items))
                elif "name" in bf:
                    w = int(bf.get("width", 1))
                    v_map, c_map = self._parse_values_and_colors(bf.get("values", {}))
                    res.append({
                        "name": str(bf["name"]).strip(),
                        "type": f"bitfield:{w}",
                        "values_map": v_map,
                        "values_colors": c_map,
                        "color": str(bf.get("color", "")).strip(),
                        "description": str(bf.get("description", "")).strip()
                    })
            if res:
                bf_by_parent.setdefault(parent_name, []).extend(res)
            return res

        def _extract_fields_list(f_list: list) -> list[dict]:
            extracted = []
            for f in f_list:
                if not isinstance(f, dict) or "name" not in f:
                    continue
                f_name = str(f["name"]).strip()
                f_type = str(f.get("type", "uint32_t")).strip()
                v_map, c_map = self._parse_values_and_colors(f.get("values", {}))
                extracted.append({
                    "name": f_name,
                    "type": f_type,
                    "values_map": v_map,
                    "values_colors": c_map,
                    "color": str(f.get("color", "")).strip(),
                    "description": str(f.get("description", "")).strip()
                })
                if "bitfields" in f and isinstance(f["bitfields"], list):
                    _extract_bitfields(f_name, f["bitfields"])
            return extracted

        if isinstance(meta.get("fields"), list):
            all_fields.extend(_extract_fields_list(meta["fields"]))
        elif isinstance(meta.get("Fields"), list):
            all_fields.extend(_extract_fields_list(meta["Fields"]))

        blocks_source = meta.get("blocks") if isinstance(meta.get("blocks"), list) else meta.get("Blocks")
        if isinstance(blocks_source, list):
            for blk in blocks_source:
                if not isinstance(blk, dict):
                    continue
                b_type = str(blk.get("block_type", "")).lower().strip()
                b_id = str(blk.get("id", "")).strip()
                blk_collected = []

                if b_type == "discriminator" and b_id:
                    d_name = str(blk.get("name") or b_id).strip()
                    d_type = str(blk.get("type", "uint8_t")).strip()
                    d_map, d_cmap = self._parse_values_and_colors(blk.get("values", {}))
                    d_desc = str(blk.get("description", "")).strip()
                    d_color = str(blk.get("color", "")).strip()
                    blk_collected.append({
                        "name": b_id,
                        "type": d_type,
                        "values_map": d_map,
                        "values_colors": d_cmap,
                        "color": d_color,
                        "description": d_desc
                    })
                    if d_name != b_id:
                        blk_collected.append({
                            "name": d_name,
                            "type": d_type,
                            "values_map": d_map,
                            "values_colors": d_cmap,
                            "color": d_color,
                            "description": d_desc
                        })
                elif b_type == "fields":
                    if "ref_struct" in blk:
                        sub_f, sub_bf, sub_blk, sub_pal = self._collect_schema_for_structure(blk["ref_struct"], visited.copy())
                        blk_collected.extend(sub_f)
                        palette.update(sub_pal)
                        for k, v in sub_bf.items():
                            bf_by_parent.setdefault(k, []).extend(v)
                        for k, v in sub_blk.items():
                            fields_by_block.setdefault(k, []).extend(v)
                    elif isinstance(blk.get("Fields"), list):
                        blk_collected.extend(_extract_fields_list(blk["Fields"]))

                elif b_type == "switch" and isinstance(blk.get("Variants"), dict):
                    for var_def in blk["Variants"].values():
                        if not isinstance(var_def, dict):
                            continue
                        if "ref_struct" in var_def:
                            sub_f, sub_bf, sub_blk, sub_pal = self._collect_schema_for_structure(var_def["ref_struct"], visited.copy())
                            blk_collected.extend(sub_f)
                            palette.update(sub_pal)
                            for k, v in sub_bf.items():
                                bf_by_parent.setdefault(k, []).extend(v)
                            for k, v in sub_blk.items():
                                fields_by_block.setdefault(k, []).extend(v)
                        elif isinstance(var_def.get("Fields"), list):
                            blk_collected.extend(_extract_fields_list(var_def["Fields"]))

                all_fields.extend(blk_collected)
                if b_id:
                    fields_by_block.setdefault(b_id, []).extend(blk_collected)

        if isinstance(meta.get("colors"), dict):
            palette.update(meta["colors"])

        visited.discard(struct_name)
        return all_fields, bf_by_parent, fields_by_block, palette
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 11 ИЗ 16) ===
    @staticmethod
    def _apply_view_item_override(base_meta: dict, override_meta: dict) -> dict:
        """Накладывает переопределения из ViewStructures (description, color, values) поверх схемы."""
        if not isinstance(override_meta, dict) or not override_meta:
            return base_meta

        merged = dict(base_meta)
        ov_desc = str(override_meta.get("description") or "").strip()
        if ov_desc:
            merged["description"] = ov_desc

        ov_color = str(override_meta.get("color") or "").strip()
        if ov_color:
            merged["color"] = ov_color

        if isinstance(override_meta.get("values"), dict):
            ov_labels, ov_colors = StructuresDisplayView._parse_values_and_colors(override_meta["values"])
            merged_labels = dict(base_meta.get("values_map", {}))
            merged_labels.update(ov_labels)
            merged_colors = dict(base_meta.get("values_colors", {}))
            merged_colors.update(ov_colors)
            merged["values_map"] = merged_labels
            merged["values_colors"] = merged_colors

        return merged

    def _build_initial_card_rows(self, card_meta: dict, target_struct_name: str = "") -> list[dict]:
        all_data = bool(card_meta.get("all_data", False))
        all_fields, bf_by_parent, fields_by_block = ([], {}, {})
        if target_struct_name:
            all_fields, bf_by_parent, fields_by_block, _ = self._collect_schema_for_structure(target_struct_name)

        fields_map = {f["name"]: f for f in all_fields}
        rows = []
        seen_keys = set()

        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue

            if "field" in item:
                f_name = str(item["field"]).strip()
                disp = str(item.get("label") or f_name).strip()
                f_meta = self._apply_view_item_override(fields_map.get(f_name, {}), item)
                rk = f"fld_{idx}_{f_name}"
                if rk not in seen_keys:
                    seen_keys.add(rk)
                    rows.append({
                        "row_key": rk,
                        "param_name": f_name,
                        "display_label": disp,
                        "description": f_meta.get("description", ""),
                        "color": f_meta.get("color", ""),
                        "value": None,
                        "type": f_meta.get("type", "uint32_t"),
                        "values_map": f_meta.get("values_map", {}),
                        "values_colors": f_meta.get("values_colors", {}),
                        "is_bit": str(f_meta.get("type", "")).startswith("bitfield:")
                    })

            elif all_data and "bitfields_of" in item:
                parent_name = str(item["bitfields_of"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                for bf_raw in bf_by_parent.get(parent_name, []):
                    bf_name = bf_raw["name"]
                    if bf_name in exclude_set:
                        continue
                    bf_info = self._apply_view_item_override(bf_raw, overrides_map.get(bf_name, {}))
                    rk = f"bf_{idx}_{parent_name}_{bf_name}"
                    if rk not in seen_keys:
                        seen_keys.add(rk)
                        rows.append({
                            "row_key": rk,
                            "param_name": bf_name,
                            "display_label": bf_name,
                            "description": bf_info.get("description", ""),
                            "color": bf_info.get("color", ""),
                            "value": None,
                            "type": bf_info["type"],
                            "values_map": bf_info.get("values_map", {}),
                            "values_colors": bf_info.get("values_colors", {}),
                            "is_bit": True
                        })

            elif all_data and "block" in item:
                block_id = str(item["block"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                for f_raw in fields_by_block.get(block_id, []):
                    f_name = f_raw["name"]
                    if f_name in exclude_set:
                        continue
                    f_info = self._apply_view_item_override(f_raw, overrides_map.get(f_name, {}))
                    rk = f"blk_{idx}_{block_id}_{f_name}"
                    if rk not in seen_keys:
                        seen_keys.add(rk)
                        rows.append({
                            "row_key": rk,
                            "param_name": f_name,
                            "display_label": f_name,
                            "description": f_info.get("description", ""),
                            "color": f_info.get("color", ""),
                            "value": None,
                            "type": f_info["type"],
                            "values_map": f_info.get("values_map", {}),
                            "values_colors": f_info.get("values_colors", {}),
                            "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                        })

        return rows
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 12 ИЗ 16) ===
    @staticmethod
    def _resolve_card_rows_from_data(card_meta: dict, unpacked_data: dict) -> list[dict]:
        items_dict = unpacked_data.get("items", {})
        bitfields_dict = unpacked_data.get("bitfields", {})
        blocks_dict = unpacked_data.get("blocks", {})

        rows = []
        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue

            if "field" in item:
                f_name = str(item["field"]).strip()
                if f_name in items_dict:
                    f_info = StructuresDisplayView._apply_view_item_override(items_dict[f_name], item)
                    disp = str(item.get("label") or f_info.get("name") or f_name).strip()
                    rows.append({
                        "row_key": f"fld_{idx}_{f_name}",
                        "param_name": f_name,
                        "display_label": disp,
                        "description": f_info.get("description", ""),
                        "color": f_info.get("color", ""),
                        "value": f_info["value"],
                        "type": f_info["type"],
                        "values_map": f_info.get("values_map", {}),
                        "values_colors": f_info.get("values_colors", {}),
                        "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                    })

            elif "bitfields_of" in item:
                parent_name = str(item["bitfields_of"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                if parent_name in bitfields_dict:
                    for bf_raw in bitfields_dict[parent_name]:
                        bf_name = bf_raw["name"]
                        if bf_name in exclude_set:
                            continue
                        bf_info = StructuresDisplayView._apply_view_item_override(
                            bf_raw, overrides_map.get(bf_name, {})
                        )
                        rows.append({
                            "row_key": f"bf_{idx}_{parent_name}_{bf_name}",
                            "param_name": bf_name,
                            "display_label": bf_name,
                            "description": bf_info.get("description", ""),
                            "color": bf_info.get("color", ""),
                            "value": bf_info["value"],
                            "type": bf_info["type"],
                            "values_map": bf_info.get("values_map", {}),
                            "values_colors": bf_info.get("values_colors", {}),
                            "is_bit": True
                        })

            elif "block" in item:
                block_id = str(item["block"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                if block_id in blocks_dict:
                    for f_raw in blocks_dict[block_id].get("fields", []):
                        f_name = f_raw["name"]
                        if f_name in exclude_set:
                            continue
                        f_info = StructuresDisplayView._apply_view_item_override(
                            f_raw, overrides_map.get(f_name, {})
                        )
                        rows.append({
                            "row_key": f"blk_{idx}_{block_id}_{f_name}",
                            "param_name": f_name,
                            "display_label": f_name,
                            "description": f_info.get("description", ""),
                            "color": f_info.get("color", ""),
                            "value": f_info["value"],
                            "type": f_info["type"],
                            "values_map": f_info.get("values_map", {}),
                            "values_colors": f_info.get("values_colors", {}),
                            "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                        })

        return rows
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 13 ИЗ 16) ===
    def _adjust_window_size(self):
        visible_widths = []
        for card_ui in self._ordered_cards:
            if card_ui.get("visible", True) and card_ui.get("has_active_data", True):
                if card_ui.get("collapsed", False):
                    visible_widths.append(self.COLLAPSED_CARD_WIDTH)
                else:
                    visible_widths.append(card_ui["frame"].width())

        if not visible_widths:
            self.setMinimumSize(320, 160)
            self.resize(450, 220)
            return

        spacing = 12
        margins_and_scrollbar = 52
        target_width = sum(visible_widths) + (len(visible_widths) - 1) * spacing + margins_and_scrollbar

        screen = self.screen() or (self.parent().screen() if self.parent() else None)
        max_screen_width = int(screen.availableGeometry().width() * 0.92) if screen else 1600
        final_width = min(target_width, max_screen_width)

        self.setMinimumSize(340, 350)
        self.resize(final_width, 520)

    def _handle_card_collapse_toggle(self, view_name: str, card_idx: int):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["collapsed"] = not card_ui.get("collapsed", False)
            self._relayout_cards()

    def _handle_card_sync_history_toggle(self, view_name: str, card_idx: int, sync_enabled: bool):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["sync_history"] = sync_enabled
            depth = card_ui.get("history_depth", 1)

            self._clear_card_grids(card_ui)
            inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                card_ui["ui_refs"],
                card_ui["last_rows"],
                depth,
                sync_enabled,
                palette=card_ui.get("colors_palette")
            )
            card_ui["inputs"] = inputs_map
            card_ui["label_widgets"] = label_widgets
            card_ui["row_labels_map"] = row_labels_map

            self._render_card_values(view_name, card_ui)

    def _handle_card_format_toggle(self, view_name: str, card_idx: int, fmt_type: str):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            cards_list[card_idx]["format"] = fmt_type
            cards_list[card_idx]["max_seen_val_w"] = self.MIN_VAL_WIDTH
            self._render_card_values(view_name, cards_list[card_idx])

    def _handle_card_depth_changed(self, view_name: str, card_idx: int, new_depth: int):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["history_depth"] = new_depth
            sync_enabled = bool(card_ui.get("sync_history", False))

            if self.history_model and new_depth > self.history_model.max_depth:
                self.history_model.set_max_depth(new_depth)

            self._clear_card_grids(card_ui)
            inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                card_ui["ui_refs"],
                card_ui["last_rows"],
                new_depth,
                sync_enabled,
                palette=card_ui.get("colors_palette")
            )
            card_ui["inputs"] = inputs_map
            card_ui["label_widgets"] = label_widgets
            card_ui["row_labels_map"] = row_labels_map

            self._render_card_values(view_name, card_ui)

    def _handle_card_clear_history(self, view_name: str, card_idx: int):
        """Очищает историю выбранной карточки и сбрасывает отображаемые значения в '—'."""
        cards_list = self.cards_registry.get(view_name, [])
        if not (0 <= card_idx < len(cards_list)):
            return
        card_ui = cards_list[card_idx]

        if self.history_model:
            self.history_model.clear_card(view_name, card_idx)

        view_meta = self.view_definitions.get(view_name, {})
        target_struct_name = view_meta.get("target_structure") or view_name
        reset_rows = self._build_initial_card_rows(card_ui["meta"], target_struct_name)

        depth = card_ui.get("history_depth", 1)
        sync_enabled = bool(card_ui.get("sync_history", False))

        self._clear_card_grids(card_ui)
        inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
            card_ui["ui_refs"],
            reset_rows,
            depth,
            sync_enabled,
            palette=card_ui.get("colors_palette")
        )
        card_ui["inputs"] = inputs_map
        card_ui["label_widgets"] = label_widgets
        card_ui["row_labels_map"] = row_labels_map
        card_ui["last_rows"] = reset_rows

        self._render_card_values(view_name, card_ui)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 14 ИЗ 16) ===
    @staticmethod
    def _get_card_branch_key(card_meta: dict, rows: list[dict]) -> tuple:
        has_block = any(isinstance(it, dict) and "block" in it for it in card_meta.get("items", []))
        if has_block:
            return tuple(r["row_key"] for r in rows)
        return ("default",)

    def _refresh_topbar(self, view_name: str):
        tb_map = self.topbar_registry.get(view_name, {})
        for src_key, entry in tb_map.items():
            info = entry.get("info")
            if not info:
                continue
            item_fmt = entry.get("format", "hex")
            val_str = self._format_value(info["value"], info["type"], item_fmt)
            matched = info.get("matched_label", "")
            suffix = f" ({matched})" if matched else ""
            entry["label_widget"].setText(f"{entry['title']}: {val_str}{suffix}")

    def _render_card_values(self, view_name: str, card_ui: dict) -> bool:
        fmt_type = card_ui.get("format", "dec")
        depth = card_ui.get("history_depth", 1)
        inputs = card_ui.get("inputs", {})
        row_labels_map = card_ui.get("row_labels_map", {})
        palette = card_ui.get("colors_palette")
        card_meta = card_ui["meta"]
        is_accumulating = self._is_sync_history_relevant(card_meta)
        sync_history = bool(card_ui.get("sync_history", False))
        card_idx = card_ui.get("card_idx", 0)
        last_rows = card_ui.get("last_rows", [])
        branch_key = self._get_card_branch_key(card_meta, last_rows)

        for r_info in last_rows:
            r_key = r_info["row_key"]
            p_name = r_info.get("param_name", "")
            edits_list = inputs.get(r_key, [])
            if not edits_list:
                continue

            hist_values = []
            if self.history_model and p_name:
                if is_accumulating:
                    hist_values = self.history_model.get_persistent_history(
                        view_name, card_idx, p_name, depth, sync_history=sync_history
                    )
                else:
                    hist_values = self.history_model.get_dynamic_history(
                        view_name, card_idx, p_name, depth, branch_key=branch_key
                    )
            elif r_info.get("value") is not None:
                hist_values = [r_info["value"]]

            current_val = hist_values[0] if hist_values else r_info.get("value")
            lbl_widget = row_labels_map.get(r_key)
            if lbl_widget is not None:
                lbl_widget.set_description(r_info.get("description", ""))
                eff_color = self._resolve_effective_row_color(r_info, current_val, palette)
                lbl_widget.apply_background_color(eff_color)

            for col_idx, edit_widget in enumerate(edits_list):
                if col_idx < len(hist_values) and hist_values[col_idx] is not None:
                    formatted = self._format_value(
                        hist_values[col_idx],
                        r_info["type"],
                        fmt_type,
                        r_info.get("values_map", {})
                    )
                    edit_widget.setText(formatted)
                else:
                    edit_widget.setText("—")

        return self._recalculate_card_widths(card_ui)

    @staticmethod
    def _to_signed_int(value: int, f_type: str) -> int:
        f_type_clean = str(f_type).lower().strip()
        is_unsigned = ("unsigned" in f_type_clean) or ("uint" in f_type_clean) or (":" in f_type_clean)
        if is_unsigned:
            return value
        if "int8" in f_type_clean or "char" in f_type_clean:
            return value if value < 128 else value - 256
        if "int16" in f_type_clean or "short" in f_type_clean:
            return value if value < 32768 else value - 65536
        if "int32" in f_type_clean or f_type_clean in ("int", "long"):
            return value if value < 2147483648 else value - 4294967296
        if "int64" in f_type_clean or "long long" in f_type_clean:
            return value if value < 9223372036854775808 else value - 18446744073709551616
        return value
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 15 ИЗ 16) ===
    @staticmethod
    def _format_value(value, f_type: str, fmt: str, values_map: dict = None) -> str:
        if isinstance(value, float):
            return f"{value:.4f}"
        if not isinstance(value, int):
            return str(value)

        f_type_clean = str(f_type).lower().strip()
        if ":" in f_type_clean:
            try:
                bit_len = int(f_type_clean.split(":")[1])
            except Exception:
                bit_len = 8
        else:
            if "8" in f_type_clean or "char" in f_type_clean:
                bit_len = 8
            elif "16" in f_type_clean or "short" in f_type_clean:
                bit_len = 16
            elif "64" in f_type_clean or "long long" in f_type_clean:
                bit_len = 64
            else:
                bit_len = 32

        if fmt == "hex":
            if bit_len <= 8:
                return f"0x{value & 0xFF:02X}"
            if bit_len <= 16:
                return f"0x{value & 0xFFFF:04X}"
            if bit_len <= 32:
                return f"0x{value & 0xFFFFFFFF:08X}"
            return f"0x{value & 0xFFFFFFFFFFFFFFFF:016X}"

        if fmt == "bin":
            if bit_len <= 8:
                return f"0b{value & ((1 << bit_len) - 1):0{bit_len}b}"
            if bit_len <= 16:
                v = value & 0xFFFF
                return f"0b{v >> 8:08b}_{v & 0xFF:08b}"
            v = value & 0xFFFFFFFF
            return f"0b{v >> 24:08b}_{v >> 16 & 0xFF:08b}_{v >> 8 & 0xFF:08b}_{v & 0xFF:08b}"

        dec_val = StructuresDisplayView._to_signed_int(value, f_type_clean)
        if values_map and dec_val in values_map:
            return f"{dec_val} ({values_map[dec_val]})"
        return str(dec_val)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 16 ИЗ 16 — КОНЕЦ ФАЙЛА) ===
    @pyqtSlot(str, dict)
    def update_view_data(self, view_name: str, unpacked_data: dict):
        items_dict = unpacked_data.get("items", {})
        unpacked_palette = unpacked_data.get("colors")

        if view_name in self.topbar_registry:
            for src_key, entry in self.topbar_registry[view_name].items():
                if src_key in items_dict:
                    entry["info"] = items_dict[src_key]
            self._refresh_topbar(view_name)

        cards_list = self.cards_registry.get(view_name, [])

        for card_ui in cards_list:
            if not card_ui.get("visible", True):
                continue

            if isinstance(unpacked_palette, dict) and unpacked_palette:
                merged_palette = dict(unpacked_palette)
                merged_palette.update(card_ui.get("colors_palette") or {})
                card_ui["colors_palette"] = merged_palette

            card_meta = card_ui["meta"]
            show_mode = card_ui["show_mode"]
            is_persistent = bool(card_meta.get("persistent", False))
            is_accumulating = self._is_sync_history_relevant(card_meta)
            depth = card_ui.get("history_depth", 1)
            card_idx = card_ui.get("card_idx", 0)

            new_rows = self._resolve_card_rows_from_data(card_meta, unpacked_data)
            has_data = len(new_rows) > 0

            if show_mode == "on_data" and not is_persistent:
                if card_ui.get("has_active_data") != has_data:
                    card_ui["has_active_data"] = has_data
                    self._relayout_cards()
                if not has_data:
                    continue

            if not has_data:
                continue

            if is_accumulating:
                merged_rows = list(card_ui["last_rows"])
                existing_map = {r["row_key"]: r for r in merged_rows}
                for r in new_rows:
                    rk = r["row_key"]
                    if rk in existing_map:
                        existing_map[rk].update(r)
                    else:
                        merged_rows.append(r)
                        existing_map[rk] = r
                effective_rows = merged_rows

                if self.history_model:
                    all_card_params = [r["param_name"] for r in effective_rows]
                    present_values = {r["param_name"]: r["value"] for r in new_rows}
                    self.history_model.record_persistent_step(view_name, card_idx, all_card_params, present_values)
            else:
                effective_rows = new_rows
                if self.history_model:
                    branch_key = self._get_card_branch_key(card_meta, new_rows)
                    values_by_param = {r["param_name"]: r["value"] for r in new_rows}
                    self.history_model.record_dynamic_frame(view_name, card_idx, values_by_param, branch_key=branch_key)

            old_keys = [r["row_key"] for r in card_ui["last_rows"]]
            new_keys = [r["row_key"] for r in effective_rows]

            if old_keys != new_keys:
                sync_enabled = bool(card_ui.get("sync_history", False))
                self._clear_card_grids(card_ui)
                inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                    card_ui["ui_refs"],
                    effective_rows,
                    depth,
                    sync_enabled,
                    palette=card_ui.get("colors_palette")
                )
                card_ui["inputs"] = inputs_map
                card_ui["label_widgets"] = label_widgets
                card_ui["row_labels_map"] = row_labels_map

            card_ui["last_rows"] = effective_rows
            self._render_card_values(view_name, card_ui)
