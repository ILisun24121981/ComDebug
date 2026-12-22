from app.views.JsonErrorNotifier import show_json_error
# === ФАЙЛ: app/views/CmdDataSettingView.py (ЧАСТЬ 1 ИЗ 5) ===
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QComboBox,
    QInputDialog, QTableWidget, QTableWidgetItem, QPushButton, QHeaderView, QMessageBox
)
from PyQt6.QtCore import Qt
from app.models.managers.CmdViewManager import CmdViewManager
from app.views.ManageItemsDialog import ManageItemsDialog


class SelectionComboBox(QComboBox):
    """Allow wheel selection only after explicit activation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._wheel_enabled = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def activate_selection(self):
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self._wheel_enabled = True

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.activate_selection()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.activate_selection()
            self.showPopup()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        self._wheel_enabled = False
        super().focusOutEvent(event)

    def wheelEvent(self, event):
        if self._wheel_enabled and self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class SelectionTableWidget(QTableWidget):
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            combo = self.cellWidget(self.currentRow(), 1)
            if isinstance(combo, SelectionComboBox):
                combo.activate_selection()
                combo.showPopup()
                event.accept()
                return
        super().keyPressEvent(event)


class CmdDataSettingView(QDialog):
    """
    Модальное окно конфигурации распределения структур отображения (PyQt6 View).
    Поддерживает создание и удаление файлов бинарных структур (Structures/)
    и визуальных отображений (ViewStructures/).
    """

    def __init__(
        self,
        saved_commands: list[str],
        available_structures: dict,
        current_config: dict,
        cmd_view_manager: CmdViewManager = None,
        parent=None
    ):
        super().__init__(parent)
        self.setWindowTitle("Настройка структур отображения данных")
        self.setFixedSize(640, 440)
        self.setModal(True)

        self.cmd_view_manager = cmd_view_manager if cmd_view_manager is not None else CmdViewManager(error_notifier=show_json_error)
        self.available_views = available_structures
        self.available_binary_structs = self.cmd_view_manager.load_available_binary_structures() or {}
        self.final_configuration = {}
        self.saved_commands = saved_commands
        self.current_config = current_config

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        layout.addWidget(QLabel("<b>Задайте соответствие ответов команд визуальным структурам View:</b>"))

        self.table = SelectionTableWidget()
        self.table.cellClicked.connect(self._activate_row_selection)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Сохраненная команда", "Отображение (ViewStructures)", "Бинарная структура"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)

        self._populate_table_data(saved_commands, current_config)

# === ФАЙЛ: app/views/CmdDataSettingView.py (ЧАСТЬ 2 ИЗ 5) ===
        buttons_layout = QHBoxLayout()

        files_grid = QGridLayout()
        files_grid.setSpacing(6)

        self.btn_create_data_struct = QPushButton("Создать структуру данных")
        self.btn_create_data_struct.setStyleSheet("font-weight: bold; color: #1D6477; padding: 4px 10px;")
        self.btn_create_data_struct.clicked.connect(self._handle_create_binary_structure_clicked)
        files_grid.addWidget(self.btn_create_data_struct, 0, 0)

        self.btn_edit_data_struct = QPushButton("Редактировать")
        self.btn_edit_data_struct.setFixedWidth(105)
        self.btn_edit_data_struct.setStyleSheet("padding: 4px 8px;")
        self.btn_edit_data_struct.clicked.connect(self._handle_edit_binary_structures_clicked)
        files_grid.addWidget(self.btn_edit_data_struct, 0, 1)

        self.btn_create_struct = QPushButton("Создать структуру отображения")
        self.btn_create_struct.setStyleSheet("font-weight: normal; color: #1D6477; padding: 4px 10px;")
        self.btn_create_struct.clicked.connect(self._handle_create_structure_clicked)
        files_grid.addWidget(self.btn_create_struct, 1, 0)

        self.btn_edit_struct = QPushButton("Редактировать")
        self.btn_edit_struct.setFixedWidth(105)
        self.btn_edit_struct.setStyleSheet("padding: 4px 8px;")
        self.btn_edit_struct.clicked.connect(self._handle_edit_view_structures_clicked)
        files_grid.addWidget(self.btn_edit_struct, 1, 1)

        buttons_layout.addLayout(files_grid)
        buttons_layout.addStretch()

        self.btn_cancel = QPushButton("Отменить")
        self.btn_cancel.setFixedWidth(90)
        self.btn_cancel.clicked.connect(self.reject)
        buttons_layout.addWidget(self.btn_cancel, alignment=Qt.AlignmentFlag.AlignBottom)

        self.btn_save = QPushButton("Сохранить")
        self.btn_save.setFixedWidth(90)
        self.btn_save.setStyleSheet(
            "font-weight: bold; background-color: #1D6477; color: white; border: 1px solid #144E5B; border-radius: 2px;"
        )
        self.btn_save.clicked.connect(self._handle_save_clicked)
        buttons_layout.addWidget(self.btn_save, alignment=Qt.AlignmentFlag.AlignBottom)

        layout.addLayout(buttons_layout)
# === ФАЙЛ: app/views/CmdDataSettingView.py (ЧАСТЬ 3 ИЗ 5) ===
    def _populate_table_data(self, saved_commands: list[str], current_config: dict):
        self.table.setRowCount(len(saved_commands))
        active_mappings = CmdViewManager.normalize_mappings(current_config.get("mappings", {}))

        for row, cmd_name in enumerate(saved_commands):
            cmd_item = QTableWidgetItem(cmd_name)
            cmd_item.setFlags(cmd_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, cmd_item)

            view_combo = SelectionComboBox()
            view_combo.addItem("— Нет —", None)

            active_view_id = active_mappings.get(cmd_name)

            for view_id in sorted(self.available_views.keys()):
                view_combo.addItem(view_id, view_id)
                if view_id == active_view_id:
                    view_combo.setCurrentIndex(view_combo.count() - 1)

            view_combo.currentIndexChanged.connect(lambda _, r=row: self._update_row_target_display(r))
            self.table.setCellWidget(row, 1, view_combo)

            target_item = QTableWidgetItem("—")
            target_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            target_item.setFlags(target_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, target_item)

            self._update_row_target_display(row)

    def _activate_row_selection(self, row: int, column: int):
        combo = self.table.cellWidget(row, 1)
        if isinstance(combo, SelectionComboBox):
            combo.activate_selection()

    def _update_row_target_display(self, row: int):
        combo = self.table.cellWidget(row, 1)
        target_item = self.table.item(row, 2)
        if combo and target_item:
            view_id = combo.currentData()
            if view_id and view_id in self.available_views:
                target_struct = self.available_views[view_id].get("target_structure", view_id)
                bin_meta = self.available_binary_structs.get(target_struct)
                if bin_meta:
                    size_txt = "Dynamic" if bin_meta.get("type") == "dynamic" else f"{bin_meta.get('size', 0)} B"
                    target_item.setText(f"{target_struct} ({size_txt})")
                else:
                    target_item.setText(f"{target_struct} (не найден)")
            else:
                target_item.setText("—")

    def _collect_current_ui_mappings(self) -> dict:
        mappings_result = {}
        for row in range(self.table.rowCount()):
            cmd_name = self.table.item(row, 0).text()
            combo = self.table.cellWidget(row, 1)
            view_id = combo.currentData() if combo else None
            if view_id:
                mappings_result[cmd_name] = view_id
        return {"mappings": CmdViewManager.serialize_mappings(mappings_result)}

# === ФАЙЛ: app/views/CmdDataSettingView.py (ЧАСТЬ 4 ИЗ 5) ===
    def _handle_create_binary_structure_clicked(self):
        """Обработчик нажатия кнопки 'Создать структуру данных' (папка Structures/)."""
        default_name = self.cmd_view_manager.generate_next_binary_struct_default_name()

        text, ok = QInputDialog.getText(
            self,
            "Создание структуры данных (Structures/)",
            "Введите название файла бинарной структуры (без .json):",
            text=default_name
        )

        if ok and text.strip():
            struct_clean_name = text.strip()
            success, message = self.cmd_view_manager.create_binary_structure_template(struct_clean_name)

            if success:
                QMessageBox.information(
                    self,
                    "Успех",
                    f"Файл бинарной структуры '{struct_clean_name}.json' успешно создан в папке Structures/!\n\n"
                    "Заполните описание пакета согласно инструкции в начале файла."
                )
                self.available_binary_structs = self.cmd_view_manager.load_available_binary_structures()
                current_ui_cfg = self._collect_current_ui_mappings()
                self._populate_table_data(self.saved_commands, current_ui_cfg)
            else:
                QMessageBox.critical(self, "Ошибка создания", f"Не удалось создать файл структуры данных.\nДетали: {message}")

    def _handle_edit_binary_structures_clicked(self):
        """Открывает модальное окно удаления файлов из папки Structures/."""
        self.available_binary_structs = self.cmd_view_manager.load_available_binary_structures()
        names = sorted(self.available_binary_structs.keys())

        dialog = ManageItemsDialog(
            names,
            title="Редактирование структур данных (Structures/)",
            empty_text="Нет сохраненных структур данных",
            files_dir=self.cmd_view_manager.structures_dir,
            parent=self
        )

        def on_delete():
            selected = dialog.get_selected_items()
            if not selected:
                QMessageBox.warning(dialog, "Внимание", "Выберите хотя бы одну структуру для удаления.")
                return
            reply = QMessageBox.question(
                dialog,
                "Подтверждение удаления",
                f"Удалить выбранные файлы структур данных ({len(selected)} шт.) с диска?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.cmd_view_manager.delete_binary_structures(selected)
                self.available_binary_structs = self.cmd_view_manager.load_available_binary_structures()
                current_ui_cfg = self._collect_current_ui_mappings()
                self._populate_table_data(self.saved_commands, current_ui_cfg)
                dialog.accept()

        dialog.delete_button.clicked.connect(on_delete)
        dialog.exec()
# === ФАЙЛ: app/views/CmdDataSettingView.py (ЧАСТЬ 5 ИЗ 5 — КОНЕЦ ФАЙЛА) ===
    def _handle_create_structure_clicked(self):
        """Обработчик нажатия кнопки 'Создать структуру отображения' (папка ViewStructures/)."""
        default_name = self.cmd_view_manager.generate_next_struct_default_name()

        text, ok = QInputDialog.getText(
            self,
            "Создание структуры отображения (ViewStructures/)",
            "Введите название файла структуры отображения (без .json):",
            text=default_name
        )

        if ok and text.strip():
            view_clean_name = text.strip()
            success, message = self.cmd_view_manager.create_empty_structure_template(view_clean_name)

            if success:
                QMessageBox.information(
                    self,
                    "Успех",
                    f"Файл отображения '{view_clean_name}.json' успешно создан в папке ViewStructures/!\n\n"
                    "Укажите в нем Target_Structure, TopBar и Cards согласно инструкции в начале файла."
                )
                self.available_views = self.cmd_view_manager.load_available_view_structures()
                current_ui_cfg = self._collect_current_ui_mappings()
                self._populate_table_data(self.saved_commands, current_ui_cfg)
            else:
                QMessageBox.critical(self, "Ошибка создания", f"Не удалось создать файл отображения.\nДетали: {message}")

    def _handle_edit_view_structures_clicked(self):
        """Открывает модальное окно удаления файлов из папки ViewStructures/."""
        self.available_views = self.cmd_view_manager.load_available_view_structures()
        names = sorted(self.available_views.keys())

        dialog = ManageItemsDialog(
            names,
            title="Редактирование структур отображения (ViewStructures/)",
            empty_text="Нет сохраненных структур отображения",
            files_dir=self.cmd_view_manager.view_structs_dir,
            parent=self
        )

        def on_delete():
            selected = dialog.get_selected_items()
            if not selected:
                QMessageBox.warning(dialog, "Внимание", "Выберите хотя бы одну структуру для удаления.")
                return
            reply = QMessageBox.question(
                dialog,
                "Подтверждение удаления",
                f"Удалить выбранные файлы структур отображения ({len(selected)} шт.) с диска?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.cmd_view_manager.delete_view_structures(selected)
                self.available_views = self.cmd_view_manager.load_available_view_structures()
                current_ui_cfg = self._collect_current_ui_mappings()
                self._populate_table_data(self.saved_commands, current_ui_cfg)
                dialog.accept()

        dialog.delete_button.clicked.connect(on_delete)
        dialog.exec()

    def _handle_save_clicked(self):
        """Событие: Сохранение пачки маппингов."""
        self.final_configuration = self._collect_current_ui_mappings()
        self.accept()

    def get_user_configuration(self) -> dict:
        return self.final_configuration
