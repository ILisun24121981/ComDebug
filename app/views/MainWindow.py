# === ФАЙЛ: app/views/MainWindow.py ===
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel
)
from PyQt6.QtCore import Qt
from app.views.ComPortView import ComPortView
from app.views.PortLoggerView import PortLoggerView
from app.views.SendCmdView import SendCmdView
from app.views.IdsPanelView import IdsPanelView
from app.views.SetAutoPatternsView import SetAutoPatternsView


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

        self.columns_layout.addWidget(self.left_widget_container)
        self.columns_layout.addLayout(self.right_column, stretch=1)
        self.main_layout.addLayout(self.columns_layout, stretch=1)

    def set_preset_mode(self, selected: bool):
        """Keep manual panels alive while hiding their controls in preset mode."""
        self.auto_patterns_view.setVisible(not selected)
        self.cmd_data_view_pannel.setVisible(not selected)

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
