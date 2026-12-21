# === ФАЙЛ: app/views/SetAutoPatternsView.py (ЦЕЛИКОМ) ===
from PyQt6.QtWidgets import QPushButton
from PyQt6.QtCore import Qt
from app.views.base import BasePatternSelectorPanel


class SetAutoPatternsView(BasePatternSelectorPanel):
    """
    Графическая панель автоопроса (PyQt6 View).
    Наследует общую сетку от BasePatternSelectorPanel и добавляет кнопку 'Остановить'.
    """

    def __init__(self, parent=None):
        super().__init__(
            radio_title="Автоопрос:",
            fallback_title="Автоопрос:",
            initial_config_text="Настроить автоопрос",
            primary_action_text="Запустить",
            parent=parent,
        )

        self.btn_start = self.btn_primary_action

        self.btn_stop = QPushButton("Остановить", self.border_frame)
        self.btn_stop.setFixedWidth(145)
        self.grid.addWidget(self.btn_stop, 2, 2, Qt.AlignmentFlag.AlignLeft)

        self.show_initial_empty_state()

    def _apply_mode_visibility(self, **kwargs):
        super()._apply_mode_visibility(**kwargs)
        if hasattr(self, "btn_stop"):
            self.btn_stop.setVisible(kwargs.get("show_primary", False))

    def set_running_ui_state(self, is_running: bool):
        self.btn_start.setEnabled(not is_running)
        self.btn_config.setEnabled(not is_running)
        self.btn_initial_config.setEnabled(not is_running)
        self.btn_stop.setEnabled(is_running)

        self.radio_saved.setEnabled(not is_running)
        self.radio_new.setEnabled(not is_running)
        self.combo_patterns.setEnabled(not is_running)
        self.input_pattern_name.setEnabled(not is_running)
        self.btn_edit_patterns.setEnabled(not is_running)
        self.btn_save_pattern.setEnabled(not is_running)
