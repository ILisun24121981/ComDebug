# === ФАЙЛ: app/controllers/SetCmdDataViewController.py (ЧАСТЬ 1 ИЗ 3) ===
from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QDialog, QMessageBox
from app.views.CmdDataSettingView import CmdDataSettingView
from app.models.managers.CmdViewManager import CmdViewManager
from app.models.managers.LogManager import LogManager
from app.views.ManageItemsDialog import ManageItemsDialog
from app.controllers.ManageAutoPollingPatternsController import ManageAutoPollingPatternsController


class SetCmdDataViewController(QObject):
    """
    Контроллер управления комплексными конфигурациями соответствия View КНБК (Gels/Aps MVC).
    """

    def __init__(self, view, config_manager, patterns_manager, main_controller, log_manager: LogManager = None):
        super().__init__()
        self.view = view
        self.config_manager = config_manager
        self.patterns_manager = patterns_manager
        self.main_controller = main_controller
        self.log_manager = log_manager if log_manager is not None else LogManager()

        self.cmd_view_manager = CmdViewManager()
        self.active_protocol = "Gels"

        self.temp_in_memory_config = {}
        self._block_radio_handler = False

        from app.controllers.StructuresDisplayController import StructuresDisplayController
        self.display_math_controller = StructuresDisplayController(
            cmd_view_manager=self.cmd_view_manager,
            patterns_manager=self.patterns_manager
        )

        self.view.mode_radio_changed.connect(self.handle_mode_radio_changed)
        self.view.btn_initial_config.clicked.connect(self._handle_config_clicked)
        self.view.btn_config.clicked.connect(self._handle_config_clicked)
        self.view.btn_save_pattern.clicked.connect(self._handle_save_clicked)
        self.view.btn_edit_patterns.clicked.connect(self.open_manage_mappings_dialog)
        self.view.combo_patterns.currentTextChanged.connect(self._handle_combo_changed)

        self.view.open_requested.connect(self.open_telemetry_display_window)
        self.live_display_dialog = None

    def configure_for_protocol(self, protocol_name: str):
        self._block_radio_handler = True
        self.active_protocol = protocol_name
        self.cmd_view_manager.invalidate_cache()
        self.refresh_patterns_list()
        self._block_radio_handler = False

    def refresh_patterns_list(self):
        names = self.cmd_view_manager.load_pattern_names(self.active_protocol)

        self.view.combo_patterns.blockSignals(True)
        self.view.combo_patterns.clear()
        if names:
            self.view.combo_patterns.addItems(names)
        self.view.combo_patterns.blockSignals(False)

        if not names:
            self.temp_in_memory_config = {}
            self.view.show_initial_empty_state()
        else:
            if self.view.radio_saved.isChecked():
                self.view.set_saved_mode_view()
                last_used = self.cmd_view_manager.get_last_selected_pattern(self.active_protocol)
                if last_used and last_used in names:
                    self.view.combo_patterns.blockSignals(True)
                    self.view.combo_patterns.setCurrentText(last_used)
                    self.view.combo_patterns.blockSignals(False)

                current_name = self.view.combo_patterns.currentText()
                if current_name:
                    cfg = self.cmd_view_manager.load_pattern_config(
                        self.active_protocol, current_name
                    )
                    if cfg:
                        self.temp_in_memory_config = cfg
            else:
                self.view.set_new_mode_view()

# === ФАЙЛ: app/controllers/SetCmdDataViewController.py (ЧАСТЬ 2 ИЗ 3) ===
    def handle_mode_radio_changed(self, is_saved_mode: bool):
        if self._block_radio_handler:
            return

        if is_saved_mode:
            if self.temp_in_memory_config and self.view.input_pattern_name.isVisible():
                res = QMessageBox.warning(
                    self.view, "Предупреждение",
                    "Текущая конфигурация отображения не сохранена.\nПереход на вкладку "
                    "'Сохраненные' сбросит текущие настройки.",
                    QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel
                )
                if res == QMessageBox.StandardButton.Cancel:
                    self._block_radio_handler = True
                    self.view.radio_new.setChecked(True)
                    self._block_radio_handler = False
                    return
                else:
                    self.temp_in_memory_config = {}

            self.view.set_saved_mode_view()
            self._handle_combo_changed(self.view.combo_patterns.currentText())
        else:
            is_accepted = self._execute_mapping_dialog()
            if is_accepted:
                self.view.set_new_mode_view()
                default_name = self.cmd_view_manager.generate_next_default_name(self.active_protocol)
                self.view.input_pattern_name.setText(default_name)
                self.view.input_pattern_name.selectAll()
                self.view.input_pattern_name.setFocus()
            else:
                self._block_radio_handler = True
                self.view.radio_saved.setChecked(True)
                self.view.set_saved_mode_view()
                self._block_radio_handler = False
                self.refresh_patterns_list()

    def _handle_config_clicked(self):
        if self.view.radio_saved.isChecked():
            current_name = self.view.combo_patterns.currentText().strip()
            if current_name:
                self.temp_in_memory_config = self.cmd_view_manager.load_pattern_config(
                    self.active_protocol, current_name
                )

        is_accepted = self._execute_mapping_dialog()
        if is_accepted:
            names = self.cmd_view_manager.load_pattern_names(self.active_protocol)
            if not names:
                self.view.set_initial_capture_name_view()
                default_name = self.cmd_view_manager.generate_next_default_name(self.active_protocol)
                self.view.input_pattern_name.setText(default_name)
                self.view.input_pattern_name.selectAll()
                self.view.input_pattern_name.setFocus()
            elif self.view.radio_saved.isChecked():
                current_name = self.view.combo_patterns.currentText().strip()
                if current_name:
                    self.cmd_view_manager.save_pattern(
                        self.active_protocol, current_name, self.temp_in_memory_config
                    )
# === ФАЙЛ: app/controllers/SetCmdDataViewController.py (ЧАСТЬ 3 ИЗ 3 — КОНЕЦ ФАЙЛА) ===
    def _execute_mapping_dialog(self) -> bool:
        saved_commands = self.patterns_manager.load_patterns_names(self.active_protocol)
        available_views = self.cmd_view_manager.load_available_view_structures()
        if available_views is None:
            return False

        existing_ui_state = (
            self.temp_in_memory_config.get("ui_state")
            if isinstance(self.temp_in_memory_config, dict)
            else None
        )

        dialog = CmdDataSettingView(
            saved_commands=saved_commands,
            available_structures=available_views,
            current_config=self.temp_in_memory_config,
            cmd_view_manager=self.cmd_view_manager,
            parent=self.view.parent()
        )

        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_cfg = dialog.get_user_configuration()
            if existing_ui_state:
                updated_cfg["ui_state"] = existing_ui_state
            self.temp_in_memory_config = updated_cfg
            return True
        return False

    def _handle_combo_changed(self, name: str):
        if self._block_radio_handler or not name or name.strip() == "":
            return
        config = self.cmd_view_manager.load_pattern_config(self.active_protocol, name)
        if config:
            self.temp_in_memory_config = config

    def _handle_save_clicked(self):
        name = self.view.input_pattern_name.text().strip()
        if not name:
            QMessageBox.warning(self.view, "Предупреждение", "Введите имя шаблона отображения данных.")
            return

        if self.cmd_view_manager.save_pattern(self.active_protocol, name, self.temp_in_memory_config):
            self.temp_in_memory_config = {}
            self._block_radio_handler = True
            self.view.radio_saved.setChecked(True)
            self._block_radio_handler = False
            self.refresh_patterns_list()
            self.view.combo_patterns.setCurrentText(name)

            try:
                if self.live_display_dialog and self.live_display_dialog.isVisible():
                    self.live_display_dialog.mark_as_saved(
                        protocol_name=self.active_protocol,
                        pattern_name=name
                    )
            except RuntimeError:
                self.live_display_dialog = None

    def open_manage_mappings_dialog(self):
        names = self.cmd_view_manager.load_pattern_names(self.active_protocol)
        dialog = ManageItemsDialog(
            names,
            title="Редактирование конфигураций отображения",
            empty_text="Нет сохраненных конфигураций",
            single_file_path=self.cmd_view_manager._get_file_path(self.active_protocol),
            parent=self.view
        )

        controller = ManageAutoPollingPatternsController(
            dialog, self.cmd_view_manager, self.active_protocol
        )
        dialog.exec()
        self.refresh_patterns_list()

    def _on_display_dialog_destroyed(self):
        self.live_display_dialog = None
        self.display_math_controller.set_active_display_dialog(None)

    def _handle_save_view_ui_state(self, ui_state: dict):
        """Сохраняет состояние карточек в выбранный шаблон или в память для несохранённого шаблона."""
        is_unsaved = self.view.radio_new.isChecked() or self.view.input_pattern_name.isVisible()
        if is_unsaved:
            if not isinstance(self.temp_in_memory_config, dict):
                self.temp_in_memory_config = {}
            self.temp_in_memory_config["ui_state"] = ui_state
            if self.live_display_dialog and self.live_display_dialog.isVisible():
                QMessageBox.information(
                    self.live_display_dialog,
                    "Настройки применены",
                    "Настройки карточек сохранены в памяти.\n"
                    "Нажмите «Сохранить» на главной панели, чтобы записать шаблон на диск."
                )
            return

        pattern_name = self.view.combo_patterns.currentText().strip()
        if not pattern_name:
            return

        cfg = self.cmd_view_manager.load_pattern_config(self.active_protocol, pattern_name, force_reload=True)
        if cfg is None:
            return
        cfg_copy = dict(cfg)
        if ui_state:
            cfg_copy["ui_state"] = ui_state
        else:
            cfg_copy.pop("ui_state", None)

        if self.cmd_view_manager.save_pattern(self.active_protocol, pattern_name, cfg_copy):
            self.temp_in_memory_config = cfg_copy
            if self.live_display_dialog and self.live_display_dialog.isVisible():
                QMessageBox.information(
                    self.live_display_dialog,
                    "Отображение сохранено",
                    f"Вид отображения для шаблона «{pattern_name}» успешно сохранён."
                )

    def open_telemetry_display_window(self):
        """Открывает визуальный монитор структур данных и запоминает последний выбранный шаблон."""
        self.cmd_view_manager.invalidate_cache()

        is_unsaved = self.view.radio_new.isChecked() or self.view.input_pattern_name.isVisible()
        if is_unsaved:
            active_mappings = CmdViewManager.normalize_mappings(self.temp_in_memory_config.get("mappings", {}))
            saved_ui_state = self.temp_in_memory_config.get("ui_state", {})
        else:
            pattern_name = self.view.combo_patterns.currentText()
            if not pattern_name:
                return
            cfg = self.cmd_view_manager.load_pattern_config(self.active_protocol, pattern_name, force_reload=True)
            if cfg is None:
                return
            active_mappings = CmdViewManager.normalize_mappings(cfg.get("mappings", {}))
            saved_ui_state = cfg.get("ui_state", {})
            self.cmd_view_manager.save_last_selected_pattern(self.active_protocol, pattern_name)

        view_definitions = self.cmd_view_manager.load_available_view_structures(force_reload=True)
        if view_definitions is None:
            return

        all_structures = self.cmd_view_manager.load_available_binary_structures(force_reload=True)
        if all_structures is None:
            return

        if self.display_math_controller.live_display_dialog is not None:
            try:
                if self.display_math_controller.live_display_dialog.isVisible():
                    self.display_math_controller.live_display_dialog.raise_()
                    self.display_math_controller.live_display_dialog.activateWindow()
                    return
            except RuntimeError:
                pass

        from app.views.StructuresDisplayView import StructuresDisplayView
        dialog = StructuresDisplayView(
            active_mappings=active_mappings,
            view_definitions=view_definitions,
            is_unsaved=is_unsaved,
            parent=None,
            all_structures=all_structures,
            log_manager=self.log_manager,
            saved_ui_state=saved_ui_state
        )
        dialog.save_ui_state_requested.connect(self._handle_save_view_ui_state)
        self.live_display_dialog = dialog
        dialog.destroyed.connect(self._on_display_dialog_destroyed)
        self.display_math_controller.set_active_display_dialog(dialog)
        dialog.show()


