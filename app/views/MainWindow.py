# === ФАЙЛ: app/views/MainWindow.py ===
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
)
from PyQt6.QtCore import Qt
from app.views.ComPortView import ComPortView
from app.views.PortLoggerView import PortLoggerView
from app.views.SendCmdView import SendCmdView
from app.views.IdsPanelView import IdsPanelView
from app.views.SetAutoPatternsView import SetAutoPatternsView
from app.views.structures_display.widgets import VerticalLabel


class MainWindow(QMainWindow):
    """Главное окно приложения (Root View Container) RSS проекта."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle("ComDebug")
        self.resize(1320, 760)
        self.setMinimumSize(1120, 500)

        central_widget = QWidget()
        central_widget.setObjectName("mainSurface")
        central_widget.setStyleSheet("QWidget#mainSurface { background: #e9eef4; }")
        self.setCentralWidget(central_widget)

        self.main_layout = QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(10, 10, 10, 10)
        self.main_layout.setSpacing(8)

        self.com_port_view = ComPortView(parent=self)
        self.main_layout.addWidget(self.com_port_view)

        self.columns_layout = QHBoxLayout()
        self.columns_layout.setSpacing(8)

        self.left_widget_container = QWidget()
        self.left_widget_container.setFixedWidth(370)

        self.left_column = QVBoxLayout(self.left_widget_container)
        self.left_column.setContentsMargins(0, 0, 0, 0)
        self.left_column.setSpacing(8)
        self._preset_selected = False
        self._left_collapsed = False
        arrow_style = (
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 11px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )
        self.left_collapse_button = QPushButton("◀", self.left_widget_container)
        self.left_collapse_button.setFixedSize(22, 22)
        self.left_collapse_button.setStyleSheet(arrow_style)
        self.left_collapse_button.setToolTip("Свернуть левую панель")
        self.left_collapse_button.clicked.connect(lambda: self._set_left_collapsed(True))
        self.left_column.addWidget(self.left_collapse_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.left_collapse_button.hide()

        self.left_collapsed_strip = QFrame()
        self.left_collapsed_strip.setObjectName("leftCollapsedStrip")
        self.left_collapsed_strip.setFixedWidth(34)
        self.left_collapsed_strip.setStyleSheet(
            "QFrame#leftCollapsedStrip { border: 1px solid #999999; "
            "border-radius: 4px; background-color: #FAFAFA; }"
        )
        strip_layout = QVBoxLayout(self.left_collapsed_strip)
        strip_layout.setContentsMargins(3, 5, 3, 6)
        self.left_expand_button = QPushButton("▶", self.left_collapsed_strip)
        self.left_expand_button.setFixedSize(26, 22)
        self.left_expand_button.setStyleSheet(arrow_style)
        self.left_expand_button.setToolTip("Развернуть левую панель")
        self.left_expand_button.clicked.connect(lambda: self._set_left_collapsed(False))
        strip_layout.addWidget(self.left_expand_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        strip_layout.setSpacing(4)
        self.left_strip_title = VerticalLabel("ПАНЕЛЬ КОМАНД", self.left_collapsed_strip)
        self.left_strip_title.setFixedWidth(26)
        self.left_strip_title.setStyleSheet(
            "QLabel { border: none; background: transparent; color: #1D6477; "
            "font-size: 12px; font-weight: bold; }"
        )
        self.left_strip_title.setToolTip("Нажмите, чтобы развернуть панель команд")
        self.left_strip_title.clicked.connect(lambda: self._set_left_collapsed(False))
        strip_layout.addWidget(self.left_strip_title, alignment=Qt.AlignmentFlag.AlignHCenter)
        strip_layout.addStretch(1)
        self.left_collapsed_strip.hide()

        self.right_column = QVBoxLayout()
        self.right_column.setSpacing(8)
        self.ids_panel_view = None

        self.send_cmd_view = SendCmdView(parent=self)
        self.left_column.addWidget(self.send_cmd_view)

        self.left_placeholder = QLabel(
            "Область отображения данных"
        )
        self.left_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.left_placeholder.setStyleSheet(
            "border: 1px dashed #9aafc5; border-radius: 4px; color: #607890; "
            "background-color: #edf2f7; font-size: 12px;"
        )
        self.left_column.addWidget(self.left_placeholder, stretch=1)

        # Панель №1: Управление циклическим автоопросом шины
        self.auto_patterns_view = SetAutoPatternsView(parent=self)

        # ВНЕДРЕНИЕ Панель №2: Привязка жестких бинарных структур данных (Gels/Aps)
        from app.views.SetCmdDataViewPannel import SetCmdDataViewPannel
        self.cmd_data_view_pannel = SetCmdDataViewPannel(parent=self)

        # Объединяющий горизонтальный ряд автоматизации (обе панели строго по 350px)
        self.automation_row_layout = QHBoxLayout()
        self.automation_row_layout.setSpacing(8)
        self.automation_row_layout.addWidget(self.auto_patterns_view, 1)
        self.automation_row_layout.addWidget(self.cmd_data_view_pannel, 1)

        from app.views.PresetView import PresetView
        self.preset_view = PresetView(self)
        self.right_column.addWidget(self.preset_view)
        self.right_column.addLayout(self.automation_row_layout)

        self.port_logger_view = PortLoggerView(parent=self)
        self.right_column.addWidget(self.port_logger_view, stretch=1)

        self.columns_layout.addWidget(self.left_collapsed_strip)
        self.columns_layout.addWidget(self.left_widget_container)
        self.columns_layout.addLayout(self.right_column, stretch=1)
        self.main_layout.addLayout(self.columns_layout, stretch=1)

    def set_preset_mode(self, selected: bool):
        """Keep manual panels alive while hiding their controls in preset mode."""
        self.auto_patterns_view.setVisible(not selected)
        self.cmd_data_view_pannel.setVisible(not selected)
        # sync() also runs on connection and polling state changes. Do not
        # override a manual expansion while the same mode remains active.
        if self._preset_selected != selected:
            self._preset_selected = selected
            self._set_left_collapsed(selected)

    def _set_left_collapsed(self, collapsed: bool):
        self._left_collapsed = bool(collapsed and self._preset_selected)
        self.left_widget_container.setVisible(not self._left_collapsed)
        self.left_collapsed_strip.setVisible(self._left_collapsed)
        self.left_collapse_button.setVisible(self._preset_selected and not self._left_collapsed)

    def set_auto_polling_panel_running_state(self, running: bool):
        self.auto_patterns_view.set_running_ui_state(running)

    def show_ids_interface(self, identifiers_map: dict):
        """Переключает левую колонку на отображение интерфейса IDS."""
        self.clear_left_column_content()
        self.left_placeholder.setVisible(False)
        self.ids_panel_view = IdsPanelView(identifiers_map, parent=self)
        self.left_column.addWidget(self.ids_panel_view, stretch=1)

    def show_default_left_interface(self):
        """Безопасно возвращает стандартную заглушку на экран."""
        self.clear_left_column_content()
        self.left_placeholder.setVisible(True)

    def clear_left_column_content(self):
        if self.ids_panel_view is not None:
            try:
                self.left_column.removeWidget(self.ids_panel_view)
                self.ids_panel_view.setParent(None)
                self.ids_panel_view.deleteLater()
            except Exception:
                pass
            self.ids_panel_view = None
