# === ФАЙЛ: app/views/SetAutoPatternsView.py (ЦЕЛИКОМ) ===
from PyQt6.QtWidgets import QToolButton, QWidget, QHBoxLayout
from PyQt6.QtCore import QSize
from app.views.PortLoggerView import _toolbar_icon
from app.views.AppStyle import polling_button_style, CONTROL_HEIGHT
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

        self.grid.removeWidget(self.btn_start)
        self.controls = QWidget(self.border_frame)
        row = QHBoxLayout(self.controls); row.setContentsMargins(0,0,0,0); row.setSpacing(8)
        self.btn_start.setText(''); self.btn_start.setFixedSize(CONTROL_HEIGHT, CONTROL_HEIGHT)
        self.btn_start.setIcon(_toolbar_icon('play','#16803c')); self.btn_start.setToolTip('Запустить опрос')
        row.addWidget(self.btn_start)
        self.btn_stop = QToolButton(self.controls)
        for button,kind,tip in [(self.btn_stop,'stop','Остановить опрос')]:
            button.setFixedSize(CONTROL_HEIGHT, CONTROL_HEIGHT); button.setIconSize(QSize(20,20)); button.setIcon(_toolbar_icon(kind)); button.setToolTip(tip); row.addWidget(button)
        self.grid.addWidget(self.controls,1,2,Qt.AlignmentFlag.AlignLeft)
        self.btn_config.setText('Настройка'); self.btn_config.setToolTip('Настройка последовательности опроса')
        self.btn_stop.setEnabled(False)
        self.btn_start.setIconSize(QSize(20,20))
        self._running = False
        self.btn_stop.setIcon(_toolbar_icon("stop", "#a63232"))
        self.btn_stop.setStyleSheet(polling_button_style("#f5e4e4", "#a63232", "#ecd0d0"))
        self.set_paused(False)

        self.show_initial_empty_state()

    def _apply_mode_visibility(self, **kwargs):
        super()._apply_mode_visibility(**kwargs)
        if hasattr(self, "btn_stop"):
            self.controls.setVisible(kwargs.get("show_primary", False))

    def set_running_ui_state(self, is_running: bool):
        self._running = is_running
        self.btn_start.setEnabled(True)
        self.set_paused(False)
        self.btn_config.setEnabled(not is_running)
        self.btn_initial_config.setEnabled(not is_running)
        self.btn_stop.setEnabled(is_running)

        self.radio_saved.setEnabled(not is_running)
        self.radio_new.setEnabled(not is_running)
        self.combo_patterns.setEnabled(not is_running)
        self.input_pattern_name.setEnabled(not is_running)
        self.btn_edit_patterns.setEnabled(not is_running)
        self.btn_save_pattern.setEnabled(not is_running)

    def set_paused(self, paused):
        running = self._running
        kind = 'pause' if running and not paused else 'play'
        self.btn_start.setIcon(_toolbar_icon(kind, '#22643d' if kind == 'play' else '#94601b'))
        self.btn_start.setToolTip('Продолжить опрос' if running and paused else 'Пауза опроса' if running else 'Запустить опрос')
        self.btn_start.setStyleSheet(
            polling_button_style("#e5f0e8", "#22643d", "#d2e6d8")
            if kind == "play" else
            polling_button_style("#f4ebd8", "#94601b", "#eddfbf")
        )
