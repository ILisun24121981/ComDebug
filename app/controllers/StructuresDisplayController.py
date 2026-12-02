# === ФАЙЛ: app/controllers/StructuresDisplayController.py (ЦЕЛИКОМ) ===
from PyQt6.QtCore import QObject, pyqtSignal
from app.models.BinaryStructureParser import BinaryStructureParser
from app.models.HistoryModel import HistoryModel


class StructuresDisplayController(QObject):
    """
    Контроллер связки бинарного парсера (Structures/), модели истории (HistoryModel)
    и визуального монитора (ViewStructures/).
    """
    packet_unpacked = pyqtSignal(str, dict)

    def __init__(self, cmd_view_manager, patterns_manager):
        super().__init__()
        self.cmd_view_manager = cmd_view_manager
        self.patterns_manager = patterns_manager
        self.parser = BinaryStructureParser()
        self.history_model = HistoryModel(max_depth=20)
        self.live_display_dialog = None

    def set_active_display_dialog(self, dialog):
        """Регистрирует текущую активную форму вывода и передает ей ссылку на модель истории."""
        self.live_display_dialog = dialog
        if self.live_display_dialog:
            if hasattr(self.live_display_dialog, "set_history_model"):
                self.live_display_dialog.set_history_model(self.history_model)

            try:
                self.packet_unpacked.disconnect()
            except TypeError:
                pass

            if hasattr(self.live_display_dialog, "update_view_data"):
                self.packet_unpacked.connect(self.live_display_dialog.update_view_data)

    def clear_history(self):
        """Сбрасывает историю телеметрии."""
        self.history_model.clear_all()

    def process_and_unpack_payload(
        self,
        active_proto: str,
        current_pattern_name: str,
        command_code: int,
        payload_bytes: bytes,
        override_config: dict = None
    ):
        """Находит View-описание для команды, распаковывает Target_Structure, пишет в историю и обновляет GUI."""
        if override_config is not None:
            config = override_config
        else:
            if not current_pattern_name:
                return
            config = self.cmd_view_manager.load_pattern_config(active_proto, current_pattern_name)

        active_mappings = config.get("mappings", {})

        target_cmd_name = None
        patterns = self.patterns_manager._read_file(active_proto)
        for p_name in patterns.keys():
            if p_name == "__service_address__":
                continue
            frame_data = self.patterns_manager.extract_pattern_data(active_proto, p_name)
            if frame_data.get("cmd_code") == command_code:
                target_cmd_name = p_name
                break

        if not target_cmd_name or target_cmd_name not in active_mappings:
            return

        view_name = active_mappings[target_cmd_name]
        all_views = self.cmd_view_manager.load_available_view_structures()
        if view_name not in all_views:
            return

        view_meta = all_views[view_name]
        target_struct_name = view_meta.get("target_structure") or view_name
        all_structures = self.cmd_view_manager.load_available_binary_structures()

        byte_order_marker = ">" if active_proto == "Aps" else "<"
        unpacked_data = self.parser.unpack(
            target_struct_name,
            all_structures,
            payload_bytes,
            byte_order_marker
        )
        if unpacked_data is None:
            return

        self.history_model.record_unpacked_data(view_name, unpacked_data)

        if self.live_display_dialog and self.live_display_dialog.isVisible():
            self.packet_unpacked.emit(view_name, unpacked_data)
