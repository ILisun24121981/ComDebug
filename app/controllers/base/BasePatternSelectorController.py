# === ФАЙЛ: app/controllers/base/BasePatternSelectorController.py (ЦЕЛИКОМ) ===
from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QDialog
from app.views.ManageItemsDialog import ManageItemsDialog
from app.controllers.ManageItemsController import ManageItemsController

class BasePatternSelectorController(QObject):
    """
    Базовый контроллер панелей выбора/создания шаблонов (SetAutoPatternsView, SetCmdDataViewPannel).
    Унифицирует переключение протокола, обновление списка шаблонов, смену радиокнопок
    и открытие диалога редактирования/удаления.
    """

    def __init__(self, view, initial_protocol: str = "Gels"):
        super().__init__()
        self.view = view
        self.active_protocol = initial_protocol
        self._block_radio_handler = False

        self.view.mode_radio_changed.connect(self.handle_mode_radio_changed)
        self.view.btn_initial_config.clicked.connect(self._handle_config_clicked)
        self.view.btn_config.clicked.connect(self._handle_config_clicked)
        self.view.btn_save_pattern.clicked.connect(self._handle_save_clicked)
        self.view.btn_edit_patterns.clicked.connect(self.open_manage_patterns_dialog)
        self.view.combo_patterns.currentTextChanged.connect(self._handle_combo_changed)

    def configure_for_protocol(self, protocol_name: str):
        """Перенастраивает панель при смене протокола или открытии COM-порта."""
        self._block_radio_handler = True
        self.active_protocol = protocol_name
        self._on_protocol_configure_prepare(protocol_name)
        self.refresh_patterns_list()
        self._block_radio_handler = False

    def _on_protocol_configure_prepare(self, protocol_name: str):
        """Хук для наследников перед обновлением списка шаблонов (например, сброс кеша)."""
        pass

    def _populate_combo_names(self, names: list[str]):
        """Безопасно заполняет QComboBox списком имён без триггера сигналов."""
        self.view.combo_patterns.blockSignals(True)
        self.view.combo_patterns.clear()
        if names:
            self.view.combo_patterns.addItems(names)
        self.view.combo_patterns.blockSignals(False)

    def _select_combo_name_silently(self, target_name: str):
        """Устанавливает текущий элемент в QComboBox без срабатывания сигнала."""
        self.view.combo_patterns.blockSignals(True)
        self.view.combo_patterns.setCurrentText(target_name)
        self.view.combo_patterns.blockSignals(False)

    def _revert_to_saved_mode_and_refresh(self):
        """Откатывает переключатель в режим 'Сохраненный' и обновляет список."""
        self._block_radio_handler = True
        self.view.radio_saved.setChecked(True)
        self.view.set_saved_mode_view()
        self._block_radio_handler = False
        self.refresh_patterns_list()

    def _activate_new_mode_with_default_name(self, default_name: str):
        """Переключает панель в режим ввода имени нового шаблона с выделением текста."""
        self.view.set_new_mode_view()
        self.view.input_pattern_name.setText(default_name)
        self.view.input_pattern_name.selectAll()
        self.view.input_pattern_name.setFocus()

    def _run_manage_dialog(
        self,
        manager,
        names: list[str],
        title: str,
        empty_text: str,
        item_accusative_plural: str = "конфигурации",
        item_genitive_singular: str = "конфигурации",
    ) -> bool:
        """Открывает стандартное окно управления элементами и возвращает True, если оно подтверждено."""
        dialog = ManageItemsDialog(
            names,
            title=title,
            empty_text=empty_text,
            single_file_path=manager._get_file_path(self.active_protocol),
            parent=self.view,
        )
        _ = ManageItemsController(
            dialog,
            manager,
            self.active_protocol,
            item_accusative_plural=item_accusative_plural,
            item_genitive_singular=item_genitive_singular,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted

    # Методы, реализуемые наследниками:
    def refresh_patterns_list(self):
        raise NotImplementedError

    def handle_mode_radio_changed(self, is_saved_mode: bool):
        raise NotImplementedError

    def _handle_config_clicked(self):
        raise NotImplementedError

    def _handle_save_clicked(self):
        raise NotImplementedError

    def _handle_combo_changed(self, name: str):
        raise NotImplementedError

    def open_manage_patterns_dialog(self):
        raise NotImplementedError
