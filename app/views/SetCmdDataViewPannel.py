# === ФАЙЛ: app/views/SetCmdDataViewPannel.py (ЦЕЛИКОМ) ===
from PyQt6.QtCore import pyqtSignal
from app.views.base import BasePatternSelectorPanel


class SetCmdDataViewPannel(BasePatternSelectorPanel):
    """
    Графическая панель управления конфигурациями отображения данных (PyQt6 View).
    Наследует общую сетку от BasePatternSelectorPanel и привязывает кнопку 'Открыть'.
    """
    open_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(
            radio_title="Отображение:",
            fallback_title="Отображение данных:",
            initial_config_text="Настроить отображение",
            primary_action_text="Открыть",
            parent=parent,
        )

        self.btn_open = self.btn_primary_action
        self.btn_open.clicked.connect(self.open_requested.emit)

        self.show_initial_empty_state()
