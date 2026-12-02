# === ФАЙЛ: app/views/ManageItemsDialog.py (ЧАСТЬ 1 ИЗ 2) ===
import os
import subprocess
import pathlib
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QCheckBox, QScrollArea, QPushButton, QWidget, QLabel, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt


class ManageItemsDialog(QDialog):
    """
    Универсальное модальное окно для просмотра, открытия и удаления списков элементов
    (команд, шаблонов автоопроса, файлов структур данных и отображения).
    """

    def __init__(
        self,
        item_names: list[str],
        title: str = "Редактирование списка",
        empty_text: str = "Список пуст",
        files_dir: pathlib.Path | str = None,
        single_file_path: pathlib.Path | str = None,
        parent=None
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(350, 400)
        self.setModal(True)

        self.checkboxes = {}
        self.empty_text = empty_text
        self.files_dir = pathlib.Path(files_dir) if files_dir else None
        self.single_file_path = pathlib.Path(single_file_path) if single_file_path else None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        self.select_all_checkbox = QCheckBox("Выделить все")
        self.select_all_checkbox.setStyleSheet("QCheckBox { color: #333333; font-weight: bold; }")
        self.select_all_checkbox.clicked.connect(self._handle_select_all_clicked)
        layout.addWidget(self.select_all_checkbox)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        line.setStyleSheet("color: #CCCCCC;")
        layout.addWidget(line)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: 1px solid #CCCCCC; background-color: #FFFFFF; border-radius: 2px;")

        container_widget = QWidget()
        self.grid = QGridLayout(container_widget)
        self.grid.setSpacing(6)
        self.grid.setContentsMargins(5, 5, 5, 5)

        self.scroll_area.setWidget(container_widget)
        layout.addWidget(self.scroll_area, stretch=1)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(10)

        self.delete_button = QPushButton("Удалить")
        self.delete_button.setFixedHeight(28)
        self.delete_button.setStyleSheet(
            "font-weight: bold; background-color: #D9534F; color: white; border: 1px solid #D43F3A; border-radius: 2px;"
        )
        buttons_layout.addWidget(self.delete_button, stretch=1)

        self.open_button = QPushButton("Открыть")
        self.open_button.setFixedHeight(28)
        self.open_button.setStyleSheet(
            "font-weight: bold; background-color: #1D6477; color: white; border: 1px solid #144E5B; border-radius: 2px;"
        )
        self.open_button.clicked.connect(self._handle_open_clicked)
        buttons_layout.addWidget(self.open_button, stretch=1)

        layout.addLayout(buttons_layout)

        # Заполняем список ПОСЛЕ создания всех кнопок
        self._build_rows(item_names)
# === ФАЙЛ: app/views/ManageItemsDialog.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
    def _build_rows(self, item_names: list[str]):
        """Заполняет список переданными элементами."""
        if not item_names:
            empty_lbl = QLabel(self.empty_text)
            empty_lbl.setStyleSheet("color: #777777; font-style: italic; padding: 5px;")
            self.grid.addWidget(empty_lbl, 0, 0)
            self.select_all_checkbox.setEnabled(False)
            self.open_button.setEnabled(False)
            return

        for row, name in enumerate(item_names):
            cb = QCheckBox(name)
            cb.setStyleSheet("""
                QCheckBox { color: #000000; font-weight: normal; padding-top: 1px; padding-bottom: 1px; }
                QCheckBox::indicator:checked {
                    border: 2px solid #1D6477;
                    background-color: #E6F2F7;
                }
            """)
            self.grid.addWidget(cb, row, 0)
            self.checkboxes[name] = cb

        self.grid.setRowStretch(len(item_names), 1)

    def _handle_select_all_clicked(self, is_checked: bool):
        for cb in self.checkboxes.values():
            cb.setChecked(is_checked)

    @staticmethod
    def _open_file_in_os(file_path: pathlib.Path):
        normalized = os.path.abspath(str(file_path))
        if os.name == "nt":
            os.startfile(normalized)
        else:
            subprocess.Popen(["xdg-open", normalized])

    def _handle_open_clicked(self):
        """Открывает выбранный файл (или файлы) в системном редакторе."""
        selected = self.get_selected_items()
        if not selected:
            QMessageBox.warning(self, "Внимание", "Выберите хотя бы один элемент для открытия.")
            return

        if self.files_dir is not None:
            opened_any = False
            for name in selected:
                target_file = self.files_dir / f"{name}.json"
                if target_file.exists():
                    self._open_file_in_os(target_file)
                    opened_any = True
                else:
                    QMessageBox.warning(self, "Файл не найден", f"Файл {target_file.name} не найден на диске.")
            if opened_any:
                self.accept()
            return

        if self.single_file_path is not None and self.single_file_path.exists():
            self._open_file_in_os(self.single_file_path)
            self.accept()
            return

        QMessageBox.information(self, "Информация", "Для данного списка не задан путь к файлам на диске.")

    def get_selected_items(self) -> list[str]:
        """Возвращает список отмеченных элементов."""
        return [name for name, cb in self.checkboxes.items() if cb.isChecked()]

    def get_selected_patterns(self) -> list[str]:
        """Псевдоним для совместимости со старыми контроллерами."""
        return self.get_selected_items()
