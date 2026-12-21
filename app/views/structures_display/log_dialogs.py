# === ФАЙЛ: app/views/structures_display/log_dialogs.py (ЧАСТЬ 1 ИЗ 2) ===
import re
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QWidget, QCheckBox
)
from PyQt6.QtCore import Qt


class CardLogNameDialog(QDialog):
    """
    Модальное окно ввода префикса имени файла лога:
    - ОК: принимает введенный префикс (если пусто — без префикса).
    - Крестик (X) / Esc: переходит дальше без добавления префикса.
    - Отменить запись: отменяет запуск лога и снимает галочку с чекбокса.
    """

    def __init__(self, base_filename: str, max_prefix_len: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Название файла лога")
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setFixedWidth(440)

        self.max_prefix_len = max(0, int(max_prefix_len))
        self.user_prefix = ""
        self.was_cancelled = False
        self._last_valid_text = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        lbl_prompt = QLabel("Введите название (префикс) для файлов лога:", self)
        lbl_prompt.setStyleSheet("font-weight: bold; color: #123E4A; font-size: 12px;")
        layout.addWidget(lbl_prompt)

        lbl_base = QLabel(f"Шаблон имени файла: {base_filename}", self)
        lbl_base.setWordWrap(True)
        lbl_base.setStyleSheet("color: #555555; font-size: 11px;")
        layout.addWidget(lbl_base)

        self.lbl_limit = QLabel(self)
        self.lbl_limit.setStyleSheet("color: #1D6477; font-size: 11px; font-weight: bold;")
        layout.addWidget(self.lbl_limit)

        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Например: Тест_прогон_1 (можно оставить пустым)")
        self.name_input.setStyleSheet(
            "border: 1px solid #999999; border-radius: 3px; padding: 4px 6px; "
            "font-size: 12px; background-color: #FFFFFF; color: #000000;"
        )
        if self.max_prefix_len <= 0:
            self.name_input.setEnabled(False)
        self.name_input.textEdited.connect(self._on_text_edited)
        layout.addWidget(self.name_input)

        self.lbl_warning = QLabel("", self)
        self.lbl_warning.setWordWrap(True)
        self.lbl_warning.setStyleSheet("color: #D9534F; font-size: 11px; font-weight: bold;")
        self.lbl_warning.setVisible(False)
        layout.addWidget(self.lbl_warning)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_ok = QPushButton("ОК", self)
        self.btn_ok.setDefault(True)
        self.btn_ok.setFixedWidth(90)
        self.btn_ok.setStyleSheet(
            "QPushButton { background-color: #1D6477; color: #FFFFFF; font-weight: bold; "
            "border-radius: 3px; padding: 5px 12px; }"
            "QPushButton:hover { background-color: #154B59; }"
        )
        self.btn_ok.clicked.connect(self._on_ok_clicked)
        btn_row.addWidget(self.btn_ok)

        self.btn_cancel = QPushButton("Отменить запись", self)
        self.btn_cancel.setFixedWidth(125)
        self.btn_cancel.setStyleSheet(
            "QPushButton { background-color: #F2F2F2; color: #333333; border: 1px solid #BBBBBB; "
            "border-radius: 3px; padding: 5px 12px; }"
            "QPushButton:hover { background-color: #E2E2E2; }"
        )
        self.btn_cancel.clicked.connect(self._on_cancel_clicked)
        btn_row.addWidget(self.btn_cancel)

        layout.addLayout(btn_row)
        self._update_counter_label(0)

    def _update_counter_label(self, current_len: int):
        remaining = max(0, self.max_prefix_len - current_len)
        self.lbl_limit.setText(
            f"Допустимо символов: {self.max_prefix_len} (введено: {current_len}, осталось: {remaining})"
        )

    def _on_text_edited(self, text: str):
        if re.search(r'[\\/:*?"<>|]', text):
            cleaned = re.sub(r'[\\/:*?"<>|]+', "", text)
            self.name_input.blockSignals(True)
            self.name_input.setText(cleaned)
            self.name_input.blockSignals(False)
            text = cleaned
            self.lbl_warning.setText("Символы \\ / : * ? \" < > | запрещены в имени файла.")
            self.lbl_warning.setVisible(True)
        else:
            self.lbl_warning.setVisible(False)

        if len(text) > self.max_prefix_len:
            truncated = text[:self.max_prefix_len]
            self.name_input.blockSignals(True)
            self.name_input.setText(truncated)
            self.name_input.blockSignals(False)
            self._last_valid_text = truncated
            self._update_counter_label(len(truncated))
            self.lbl_warning.setText(
                f"Достигнуто максимальное ограничение длины имени файла ({self.max_prefix_len} симв.). Ввод остановлен."
            )
            self.lbl_warning.setVisible(True)
        else:
            self._last_valid_text = text
            self._update_counter_label(len(text))

    def _on_ok_clicked(self):
        self.user_prefix = self.name_input.text().strip()
        self.was_cancelled = False
        self.accept()

    def _on_cancel_clicked(self):
        self.user_prefix = ""
        self.was_cancelled = True
        self.reject()

    def reject(self):
        """Закрытие крестиком (X) или Esc — запускаем запись лога без добавления префикса."""
        if not self.was_cancelled:
            self.user_prefix = ""
        super().reject()
# === ФАЙЛ: app/views/structures_display/log_dialogs.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
class CardLogSelectionDialog(QDialog):
    """Модальное окно выбора карточек, для которых ведется запись лога."""

    def __init__(self, cards_list: list[dict], is_editing_active: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Выбор карточек для записи лога")
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setMinimumWidth(360)

        self.selected_cards: list[dict] = []
        self._card_checkboxes: list[tuple[QCheckBox, dict]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        lbl_title = QLabel("Отметьте карточки для записи логов:", self)
        lbl_title.setStyleSheet("font-weight: bold; color: #123E4A; font-size: 12px;")
        layout.addWidget(lbl_title)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(280)
        scroll.setStyleSheet("QScrollArea { border: 1px solid #CCCCCC; border-radius: 3px; background-color: #FFFFFF; }")

        list_widget = QWidget(scroll)
        list_widget.setStyleSheet("background-color: #FFFFFF;")
        list_layout = QVBoxLayout(list_widget)
        list_layout.setContentsMargins(10, 8, 10, 8)
        list_layout.setSpacing(6)

        for card_ui in cards_list:
            cb = QCheckBox(card_ui["base_label"], list_widget)
            cb.setChecked(bool(card_ui.get("is_logging", False)) if is_editing_active else True)
            cb.setStyleSheet("QCheckBox { color: #000000; font-size: 12px; spacing: 8px; }")
            list_layout.addWidget(cb)
            self._card_checkboxes.append((cb, card_ui))

        list_layout.addStretch()
        scroll.setWidget(list_widget)
        layout.addWidget(scroll)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_ok = QPushButton("ОК", self)
        self.btn_ok.setDefault(True)
        self.btn_ok.setFixedWidth(90)
        self.btn_ok.setStyleSheet(
            "QPushButton { background-color: #1D6477; color: #FFFFFF; font-weight: bold; "
            "border-radius: 3px; padding: 5px 12px; }"
            "QPushButton:hover { background-color: #154B59; }"
        )
        self.btn_ok.clicked.connect(self._on_ok)
        btn_row.addWidget(self.btn_ok)

        cancel_text = "Отмена" if is_editing_active else "Отменить запись"
        self.btn_cancel = QPushButton(cancel_text, self)
        self.btn_cancel.setFixedWidth(125)
        self.btn_cancel.setStyleSheet(
            "QPushButton { background-color: #F2F2F2; color: #333333; border: 1px solid #BBBBBB; "
            "border-radius: 3px; padding: 5px 12px; }"
            "QPushButton:hover { background-color: #E2E2E2; }"
        )
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        layout.addLayout(btn_row)

    def _on_ok(self):
        self.selected_cards = [card_ui for cb, card_ui in self._card_checkboxes if cb.isChecked()]
        self.accept()
