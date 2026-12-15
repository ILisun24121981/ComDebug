# === ФАЙЛ: app/controllers/StructuresDisplayController.py (ЧАСТЬ 1 ИЗ 1 — ЦЕЛИКОМ) ===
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

    def _is_display_window_open(self) -> bool:
        """Проверяет, открыто ли в данный момент окно визуального монитора."""
        if self.live_display_dialog is None:
            return False
        try:
            return bool(self.live_display_dialog.isVisible())
        except RuntimeError:
            self.live_display_dialog = None
            return False

    def process_and_unpack_payload(
        self,
        active_proto: str,
        current_pattern_name: str,
        command_code: int,
        payload_bytes: bytes,
        override_config: dict = None,
        sent_cmd_name: str = ""
    ) -> str | None:
        """
        Находит View-описание для команды, распаковывает Target_Structure и обновляет GUI.
        Возвращает текст предупреждения для лога порта, если окно отображения открыто,
        а данных для отображения нет или их не хватает.
        """
        if override_config is not None:
            config = override_config
        else:
            if not current_pattern_name:
                return None
            config = self.cmd_view_manager.load_pattern_config(active_proto, current_pattern_name)

        if not isinstance(config, dict):
            return None

        active_mappings = config.get("mappings", {})

        target_cmd_name = None
        if sent_cmd_name and sent_cmd_name in active_mappings:
            target_cmd_name = sent_cmd_name
        else:
            patterns = self.patterns_manager._read_file(active_proto)
            for p_name in patterns.keys():
                if p_name == "__service_address__":
                    continue
                frame_data = self.patterns_manager.extract_pattern_data(active_proto, p_name)
                if frame_data.get("cmd_code") == command_code and p_name in active_mappings:
                    target_cmd_name = p_name
                    break

        if not target_cmd_name or target_cmd_name not in active_mappings:
            return None

        view_name = active_mappings[target_cmd_name]
        all_views = self.cmd_view_manager.load_available_view_structures()
        if not all_views or view_name not in all_views:
            return None

        is_dialog_open = self._is_display_window_open()

        if not payload_bytes:
            return f"Отображение [{view_name}]: в ответе отсутствуют данные (0 байт)" if is_dialog_open else None

        view_meta = all_views[view_name]
        target_struct_name = view_meta.get("target_structure") or view_name
        all_structures = self.cmd_view_manager.load_available_binary_structures()
        if not all_structures:
            return None

        byte_order_marker = ">" if active_proto == "Aps" else "<"
        unpacked_data = self.parser.unpack(
            target_struct_name,
            all_structures,
            payload_bytes,
            byte_order_marker
        )
        if unpacked_data is None:
            return f"Отображение [{view_name}]: структура '{target_struct_name}' не найдена" if is_dialog_open else None

        unpack_warning = unpacked_data.get("unpack_warning")
        has_any_parsed_values = bool(
            unpacked_data.get("items")
            or any(
                blk.get("records")
                for blk in unpacked_data.get("repeat_blocks", {}).values()
            )
        )

        if has_any_parsed_values:
            if not is_dialog_open:
                self._record_history_background(view_name, view_meta, unpacked_data)
            else:
                self.packet_unpacked.emit(view_name, unpacked_data)

        if not is_dialog_open:
            return None

        if unpack_warning:
            return f"Отображение [{view_name}]: {unpack_warning}"

        if not has_any_parsed_values:
            return f"Отображение [{view_name}]: в ответе нет данных для отображения ({len(payload_bytes)} байт)"

        from app.views.StructuresDisplayView import StructuresDisplayView
        has_view_data = False
        for tb_item in view_meta.get("top_bar", []):
            if isinstance(tb_item, dict) and str(tb_item.get("source", "")).strip() in unpacked_data.get("items", {}):
                has_view_data = True
                break

        if not has_view_data:
            for card_meta in view_meta.get("cards", []):
                if not isinstance(card_meta, dict) or not card_meta.get("visible", True):
                    continue
                if (
                    StructuresDisplayView._resolve_card_rows_from_data(card_meta, unpacked_data)
                    or StructuresDisplayView._resolve_card_repeat_entries(card_meta, unpacked_data)
                ):
                    has_view_data = True
                    break

        if not has_view_data:
            return f"Отображение [{view_name}]: в ответе недостаточно данных для заполнения карточек"

        return None

    def _record_history_background(self, view_name: str, view_meta: dict, unpacked_data: dict):
        """Записывает историю всех карточек представления в фоне, пока окно монитора закрыто."""
        import datetime
        from app.views.StructuresDisplayView import StructuresDisplayView

        for card_idx, card_meta in enumerate(view_meta.get("cards", [])):
            if not isinstance(card_meta, dict) or not card_meta.get("visible", True):
                continue

            new_rows = StructuresDisplayView._resolve_card_rows_from_data(card_meta, unpacked_data)
            repeat_entries = StructuresDisplayView._resolve_card_repeat_entries(card_meta, unpacked_data)
            if not new_rows and not repeat_entries:
                continue

            if new_rows:
                is_accumulating = StructuresDisplayView._is_sync_history_relevant(card_meta)
                if is_accumulating:
                    all_params = [r["param_name"] for r in new_rows]
                    present_vals = {r["param_name"]: r["value"] for r in new_rows}
                    self.history_model.record_persistent_step(view_name, card_idx, all_params, present_vals)
                else:
                    branch_key = StructuresDisplayView._get_card_branch_key(card_meta, new_rows)
                    vals_by_param = {r["param_name"]: r["value"] for r in new_rows}
                    self.history_model.record_dynamic_frame(view_name, card_idx, vals_by_param, branch_key=branch_key)

            if repeat_entries:
                ts_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
                for rep in repeat_entries:
                    self.history_model.record_repeat_frame(
                        view_name,
                        card_idx,
                        rep["block_id"],
                        {
                            "timestamp": ts_str,
                            "records": rep["records"],
                            "trailing_bytes": rep["trailing_bytes"]
                        }
                    )
