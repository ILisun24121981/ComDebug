# === ФАЙЛ: app/views/base/BasePatternSelectorPanel.py (ЦЕЛИКОМ) ===
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QComboBox, QPushButton, QRadioButton, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal


class BasePatternSelectorPanel(QWidget):
    """
    Базовая графическая панель управления шаблонами (PyQt6 View).
    Объединяет общую сетку, стили и переключение состояний для SetAutoPatternsView
    и SetCmdDataViewPannel.
    """
    mode_radio_changed = pyqtSignal(bool)  # True - Saved, False - New

    PANEL_STYLESHEET = """
        QFrame { 
            border: 1px solid #CCCCCC; 
            border-radius: 3px; 
            background-color: #FAFAFA; 
        }
        QLabel { 
            border: none; 
            background-color: transparent; 
            color: #333333; 
            font-weight: bold; 
        }
        QLineEdit, QComboBox { 
            border: 1px solid #B0B0B0; 
            border-radius: 2px; 
            background-color: #FFFFFF; 
            padding-left: 3px; 
            height: 22px;
        }
        QPushButton { 
            border: 1px solid #999999; 
            border-radius: 2px; 
            background-color: #EAEAEA; 
            color: #222222; 
            font-size: 11px; 
            height: 24px;
        }
        QPushButton:hover { border-color: #666666; background-color: #DFDFDF; }
        QRadioButton { background-color: transparent; color: #000000; }
        QRadioButton::indicator { width: 12px; height: 12px; border: 1px solid #777777; border-radius: 7px; background-color: #FFFFFF; }
        QRadioButton::indicator:checked { border: 2px solid #1D6477; background-color: #E6F2F7; width: 8px; height: 8px; padding: 2px; border-radius: 7px; }
    """

    PRIMARY_ACTION_STYLE = (
        "font-weight: bold; background-color: #E6F2F7; border-color: #1D6477; color: #1D6477;"
    )

    def __init__(
        self,
        radio_title: str,
        fallback_title: str,
        initial_config_text: str,
        primary_action_text: str,
        parent=None
    ):
        super().__init__(parent)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.border_frame = QFrame(self)
        self.border_frame.setStyleSheet(self.PANEL_STYLESHEET)

        self.grid = QGridLayout(self.border_frame)
        self.grid.setContentsMargins(12, 12, 12, 12)
        self.grid.setSpacing(6)
        self.main_layout.addWidget(self.border_frame)

        self.setFixedWidth(350)

        self.radio_container = QWidget(self.border_frame)
        radio_layout = QHBoxLayout(self.radio_container)
        radio_layout.setContentsMargins(0, 0, 0, 0)
        radio_layout.setSpacing(12)

        self.lbl_radio_title = QLabel(radio_title, self.radio_container)
        radio_layout.addWidget(self.lbl_radio_title)

        self.radio_saved = QRadioButton("Сохраненный", self.radio_container)
        self.radio_new = QRadioButton("Новый", self.radio_container)

        self.radio_saved.toggled.connect(lambda ch: self.mode_radio_changed.emit(True) if ch else None)
        self.radio_new.toggled.connect(lambda ch: self.mode_radio_changed.emit(False) if ch else None)

        radio_layout.addWidget(self.radio_saved)
        radio_layout.addWidget(self.radio_new)
        radio_layout.addStretch()
        self.grid.addWidget(self.radio_container, 0, 0, 1, 3, Qt.AlignmentFlag.AlignLeft)

        self.lbl_fallback = QLabel(fallback_title, self.border_frame)
        self.grid.addWidget(self.lbl_fallback, 0, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)

        self.btn_initial_config = QPushButton(initial_config_text, self.border_frame)
        self.btn_initial_config.setFixedWidth(175)
        self.grid.addWidget(self.btn_initial_config, 1, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)

        self.combo_patterns = QComboBox(self.border_frame)
        self.combo_patterns.setFixedWidth(175)
        self.grid.addWidget(self.combo_patterns, 1, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)

        self.input_pattern_name = QLineEdit(self.border_frame)
        self.input_pattern_name.setFixedWidth(175)
        self.input_pattern_name.setPlaceholderText("Имя шаблона")
        self.grid.addWidget(self.input_pattern_name, 1, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)

        self.btn_primary_action = QPushButton(primary_action_text, self.border_frame)
        self.btn_primary_action.setFixedWidth(145)
        self.btn_primary_action.setStyleSheet(self.PRIMARY_ACTION_STYLE)
        self.grid.addWidget(self.btn_primary_action, 1, 2, Qt.AlignmentFlag.AlignLeft)

        self.btn_save_pattern = QPushButton("Сохранить", self.border_frame)
        self.btn_save_pattern.setFixedWidth(90)
        self.grid.addWidget(self.btn_save_pattern, 2, 0, Qt.AlignmentFlag.AlignLeft)

        self.btn_edit_patterns = QPushButton("Редактировать", self.border_frame)
        self.btn_edit_patterns.setFixedWidth(90)
        self.grid.addWidget(self.btn_edit_patterns, 2, 0, Qt.AlignmentFlag.AlignLeft)

        self.btn_config = QPushButton("Настроить", self.border_frame)
        self.btn_config.setFixedWidth(80)
        self.grid.addWidget(self.btn_config, 2, 1, Qt.AlignmentFlag.AlignLeft)

        self.grid.setRowStretch(3, 1)
        self.radio_saved.setChecked(True)

    def _apply_mode_visibility(
        self,
        *,
        show_radio: bool,
        show_initial_btn: bool,
        show_combo: bool,
        show_name_input: bool,
        show_primary: bool,
        show_config: bool,
        show_edit: bool,
        show_save: bool,
    ):
        self.radio_container.setVisible(show_radio)
        self.lbl_fallback.setVisible(not show_radio)
        self.btn_initial_config.setVisible(show_initial_btn)
        self.combo_patterns.setVisible(show_combo)
        self.input_pattern_name.setVisible(show_name_input)
        self.btn_primary_action.setVisible(show_primary)
        self.btn_config.setVisible(show_config)
        self.btn_edit_patterns.setVisible(show_edit)
        self.btn_save_pattern.setVisible(show_save)

    def show_initial_empty_state(self):
        self._apply_mode_visibility(
            show_radio=False,
            show_initial_btn=True,
            show_combo=False,
            show_name_input=False,
            show_primary=False,
            show_config=False,
            show_edit=False,
            show_save=False,
        )

    def set_initial_capture_name_view(self):
        self._apply_mode_visibility(
            show_radio=False,
            show_initial_btn=False,
            show_combo=False,
            show_name_input=True,
            show_primary=True,
            show_config=True,
            show_edit=False,
            show_save=True,
        )

    def set_saved_mode_view(self):
        self._apply_mode_visibility(
            show_radio=True,
            show_initial_btn=False,
            show_combo=True,
            show_name_input=False,
            show_primary=True,
            show_config=True,
            show_edit=True,
            show_save=False,
        )

    def set_new_mode_view(self):
        self._apply_mode_visibility(
            show_radio=True,
            show_initial_btn=False,
            show_combo=False,
            show_name_input=True,
            show_primary=True,
            show_config=True,
            show_edit=False,
            show_save=True,
        )
