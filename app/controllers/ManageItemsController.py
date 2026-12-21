# === ФАЙЛ: app/controllers/ManageItemsController.py (ЦЕЛИКОМ) ===
from PyQt6.QtWidgets import QMessageBox
from app.views.ManageItemsDialog import ManageItemsDialog

class ManageItemsController:
    """
    Универсальный контроллер модального диалога просмотра, открытия и удаления
    сохранённых шаблонов (команд, автоопроса, конфигураций отображения).
    """

    def __init__(
        self,
        view: ManageItemsDialog,
        manager,
        protocol_name: str,
        item_accusative_plural: str = "элементы",
        item_genitive_singular: str = "элемента",
    ):
        self.view = view
        self.manager = manager
        self.protocol_name = protocol_name
        self._item_accusative_plural = item_accusative_plural
        self._item_genitive_singular = item_genitive_singular

        self.view.delete_button.clicked.connect(self.handle_delete_action)

    def handle_delete_action(self):
        selected_names = self.view.get_selected_items()

        if not selected_names:
            QMessageBox.warning(
                self.view,
                "Предупреждение",
                f"Не выбрано ни одного {self._item_genitive_singular} для удаления.",
            )
            return

        confirm = QMessageBox.question(
            self.view,
            "Подтверждение",
            f"Вы действительно хотите удалить выбранные {self._item_accusative_plural} ({len(selected_names)} шт.)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if confirm == QMessageBox.StandardButton.Yes:
            if self.manager.delete_patterns(self.protocol_name, selected_names):
                QMessageBox.information(
                    self.view,
                    "Успех",
                    f"Выбранные {self._item_accusative_plural} успешно удалены.",
                )
                self.view.accept()
