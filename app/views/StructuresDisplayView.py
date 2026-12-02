# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 1 ИЗ 6) ===
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QScrollArea, QWidget, QFrame, QRadioButton, QButtonGroup
)
from PyQt6.QtCore import Qt, pyqtSlot


class StructuresDisplayView(QDialog):
    """
    Визуальный монитор декомпозиции данных (MVC View).
    Строит верхнюю панель (TopBar) и карточки (Cards) по правилам из ViewStructures/.
    Не зависит от бинарной разметки протокола.
    """

    def __init__(self, active_mappings: dict, view_definitions: dict, is_unsaved: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Монитор декомпозиции структур данных")

        self.view_definitions = view_definitions

        # Реестры верхней панели: {view_name: {source_key: {"label_widget": QLabel, "title": str, "info": dict}}}
        self.topbar_registry = {}

        # Реестры карточек: {view_name: [ {card_meta, frame, title_lbl, grid, inputs, formats, last_rows} ]}
        self.cards_registry = {}

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        self.topbar_frame = QFrame()
        self.topbar_frame.setStyleSheet("""
            QFrame {
                border: 1px solid #1D6477;
                border-radius: 4px;
                background-color: #E6F2F7;
            }
            QLabel {
                border: none;
                background: transparent;
                color: #123E4A;
                font-size: 12px;
                font-weight: bold;
            }
        """)
        self.topbar_layout = QHBoxLayout(self.topbar_frame)
        self.topbar_layout.setContentsMargins(10, 6, 10, 6)
        self.topbar_layout.setSpacing(18)
        self.topbar_frame.setVisible(False)
        main_layout.addWidget(self.topbar_frame)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: none; background-color: #EAEAEA;")

        self.scroll_content_widget = QWidget()
        self.horizontal_layout = QHBoxLayout(self.scroll_content_widget)
        self.horizontal_layout.setContentsMargins(5, 5, 5, 5)
        self.horizontal_layout.setSpacing(12)
        self.horizontal_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        self._build_all_views(active_mappings, view_definitions)

        self.scroll_area.setWidget(self.scroll_content_widget)
        main_layout.addWidget(self.scroll_area, stretch=1)

        self.unsaved_label = QLabel("Данный шаблон отображения не сохранен")
        self.unsaved_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.unsaved_label.setStyleSheet(
            "color: #D9534F; font-weight: bold; font-size: 12px; padding: 2px;"
        )
        self.unsaved_label.setVisible(is_unsaved)
        main_layout.addWidget(self.unsaved_label)

        self._adjust_window_size()
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 2 ИЗ 6) ===
    def _create_card_frame(self, title_text: str, on_format_changed) -> tuple[QFrame, QLabel, QGridLayout]:
        frame = QFrame()
        frame.setFixedWidth(290)
        frame.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
            QRadioButton { background: transparent; color: #000000; font-size: 11px; font-weight: normal; }
            QRadioButton::indicator { width: 12px; height: 12px; border: 1px solid #777777; border-radius: 7px; background-color: #FFFFFF; }
            QRadioButton::indicator:checked { border: 2px solid #1D6477; background-color: #E6F2F7; width: 8px; height: 8px; padding: 2px; border-radius: 7px; }
        """)

        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(8, 8, 8, 8)
        frame_layout.setSpacing(2)

        title_lbl = QLabel(title_text)
        title_lbl.setStyleSheet("color: #1D6477; font-size: 12px; font-weight: bold; padding-bottom: 2px;")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setWordWrap(True)
        frame_layout.addWidget(title_lbl)

        format_widget = QWidget()
        format_widget.setStyleSheet("border: none; background: transparent;")
        format_layout = QHBoxLayout(format_widget)
        format_layout.setContentsMargins(0, 0, 0, 4)
        format_layout.setSpacing(12)

        rb_dec = QRadioButton("Dec")
        rb_hex = QRadioButton("Hex")
        rb_bin = QRadioButton("Bin")
        rb_dec.setChecked(True)

        bg = QButtonGroup(frame)
        bg.addButton(rb_dec)
        bg.addButton(rb_hex)
        bg.addButton(rb_bin)

        rb_dec.toggled.connect(lambda ch: on_format_changed("dec") if ch else None)
        rb_hex.toggled.connect(lambda ch: on_format_changed("hex") if ch else None)
        rb_bin.toggled.connect(lambda ch: on_format_changed("bin") if ch else None)

        format_layout.addStretch()
        format_layout.addWidget(rb_dec)
        format_layout.addWidget(rb_hex)
        format_layout.addWidget(rb_bin)
        format_layout.addStretch()
        frame_layout.addWidget(format_widget)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        line.setStyleSheet("color: #DDDDDD; margin-bottom: 4px;")
        frame_layout.addWidget(line)

        grid_widget = QWidget()
        grid_widget.setStyleSheet("border: none; background: transparent;")
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)

        frame_layout.addWidget(grid_widget)
        frame_layout.addStretch()
        return frame, title_lbl, grid
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 3 ИЗ 6) ===
    @staticmethod
    def _clear_grid_layout(grid: QGridLayout):
        while grid.count():
            item = grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()

    def _populate_grid_rows(self, grid: QGridLayout, rows_meta: list[dict]) -> dict[str, QLineEdit]:
        inputs_map = {}
        if not rows_meta:
            empty_lbl = QLabel("Ожидание данных...")
            empty_lbl.setStyleSheet("color: #777777; font-style: italic; font-weight: normal;")
            grid.addWidget(empty_lbl, 0, 0, 1, 2)
            return inputs_map

        for row_idx, r_info in enumerate(rows_meta):
            row_key = r_info["row_key"]
            display_label = r_info["display_label"]
            is_bit = r_info.get("is_bit", False)

            lbl_name = QLabel(display_label)
            lbl_name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if is_bit:
                lbl_name.setStyleSheet("color: #1D6477; font-weight: normal; font-size: 11px;")
            grid.addWidget(lbl_name, row_idx, 0)

            val_input = QLineEdit("—")
            val_input.setReadOnly(True)
            val_input.setFixedWidth(140)
            grid.addWidget(val_input, row_idx, 1)

            inputs_map[row_key] = val_input

        return inputs_map

    def _build_all_views(self, active_mappings: dict, view_definitions: dict):
        used_view_names = set(active_mappings.values())
        if not used_view_names:
            empty_lbl = QLabel("В текущей конфигурации отображения нет назначенных представлений View.")
            empty_lbl.setStyleSheet("color: #666666; font-style: italic; font-size: 13px;")
            self.horizontal_layout.addWidget(empty_lbl)
            return

        for view_name in sorted(used_view_names):
            if view_name not in view_definitions:
                continue

            view_meta = view_definitions[view_name]
            self.topbar_registry[view_name] = {}
            self.cards_registry[view_name] = []

            # 1. Инициализация верхней панели TopBar
            for tb_item in view_meta.get("top_bar", []):
                if not isinstance(tb_item, dict):
                    continue
                src = str(tb_item.get("source", "")).strip()
                if not src:
                    continue
                title = str(tb_item.get("label") or src).strip()
                lbl = QLabel(f"{title}: —")
                self.topbar_layout.addWidget(lbl)
                self.topbar_registry[view_name][src] = {
                    "label_widget": lbl,
                    "title": title,
                    "info": None
                }
                self.topbar_frame.setVisible(True)

            # 2. Инициализация карточек Cards
            for card_idx, card_meta in enumerate(view_meta.get("cards", [])):
                if not isinstance(card_meta, dict):
                    continue
                c_label = str(card_meta.get("label", f"Карточка #{card_idx + 1}")).strip()
                show_mode = str(card_meta.get("show_mode", "always")).lower().strip()
                is_visible_cfg = bool(card_meta.get("visible", True))

                frame, title_lbl, grid = self._create_card_frame(
                    c_label.upper(),
                    lambda fmt, v=view_name, idx=card_idx: self._handle_card_format_toggle(v, idx, fmt)
                )

                # Начальная отрисовка статически известных полей (с прочерками)
                initial_rows = self._build_initial_card_rows(card_meta)
                inputs_map = self._populate_grid_rows(grid, initial_rows)

                is_initially_visible = is_visible_cfg and (show_mode != "on_data")
                frame.setVisible(is_initially_visible)

                self.cards_registry[view_name].append({
                    "meta": card_meta,
                    "base_label": c_label,
                    "show_mode": show_mode,
                    "visible": is_visible_cfg,
                    "frame": frame,
                    "title_lbl": title_lbl,
                    "grid": grid,
                    "inputs": inputs_map,
                    "format": "dec",
                    "last_rows": initial_rows
                })
                self.horizontal_layout.addWidget(frame)

        if self.topbar_frame.isVisible():
            self.topbar_layout.addStretch()
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 4 ИЗ 6) ===
    @staticmethod
    def _build_initial_card_rows(card_meta: dict) -> list[dict]:
        """Формирует начальные строки для явно указанных field-элементов карточки."""
        rows = []
        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue
            if "field" in item:
                f_name = str(item["field"]).strip()
                disp = str(item.get("label") or f_name).strip()
                rows.append({
                    "row_key": f"fld_{idx}_{f_name}",
                    "display_label": disp,
                    "value": None,
                    "type": "uint32_t",
                    "values_map": {},
                    "is_bit": False
                })
        return rows

    @staticmethod
    def _resolve_card_rows_from_data(card_meta: dict, unpacked_data: dict) -> list[dict]:
        """Собирает актуальные строки карточки на основе распакованных данных пакета."""
        items_dict = unpacked_data.get("items", {})
        bitfields_dict = unpacked_data.get("bitfields", {})
        blocks_dict = unpacked_data.get("blocks", {})

        rows = []
        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue

            if "field" in item:
                f_name = str(item["field"]).strip()
                if f_name in items_dict:
                    f_info = items_dict[f_name]
                    disp = str(item.get("label") or f_info.get("name") or f_name).strip()
                    rows.append({
                        "row_key": f"fld_{idx}_{f_name}",
                        "display_label": disp,
                        "value": f_info["value"],
                        "type": f_info["type"],
                        "values_map": f_info.get("values_map", {}),
                        "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                    })

            elif "bitfields_of" in item:
                parent_name = str(item["bitfields_of"]).strip()
                exclude_set = set(item.get("exclude", []))
                if parent_name in bitfields_dict:
                    for bf_info in bitfields_dict[parent_name]:
                        bf_name = bf_info["name"]
                        if bf_name in exclude_set:
                            continue
                        rows.append({
                            "row_key": f"bf_{idx}_{parent_name}_{bf_name}",
                            "display_label": bf_name,
                            "value": bf_info["value"],
                            "type": bf_info["type"],
                            "values_map": bf_info.get("values_map", {}),
                            "is_bit": True
                        })

            elif "block" in item:
                block_id = str(item["block"]).strip()
                exclude_set = set(item.get("exclude", []))
                if block_id in blocks_dict:
                    for f_info in blocks_dict[block_id].get("fields", []):
                        f_name = f_info["name"]
                        if f_name in exclude_set:
                            continue
                        rows.append({
                            "row_key": f"blk_{idx}_{block_id}_{f_name}",
                            "display_label": f_name,
                            "value": f_info["value"],
                            "type": f_info["type"],
                            "values_map": f_info.get("values_map", {}),
                            "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                        })

        return rows
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 5 ИЗ 6) ===
    def _adjust_window_size(self):
        visible_cards = 0
        for i in range(self.horizontal_layout.count()):
            item = self.horizontal_layout.itemAt(i)
            w = item.widget() if item else None
            if w and isinstance(w, QFrame) and not w.isHidden():
                visible_cards += 1

        if visible_cards == 0:
            self.setMinimumSize(320, 160)
            self.resize(450, 220)
            return

        frame_width = 290
        spacing = 12
        margins_and_scrollbar = 52
        target_width = visible_cards * frame_width + (visible_cards - 1) * spacing + margins_and_scrollbar

        screen = self.screen() or (self.parent().screen() if self.parent() else None)
        max_screen_width = int(screen.availableGeometry().width() * 0.92) if screen else 1600
        final_width = min(target_width, max_screen_width)

        self.setMinimumSize(min(340, final_width), 350)
        self.resize(final_width, 520)

    def _handle_card_format_toggle(self, view_name: str, card_idx: int, fmt_type: str):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            cards_list[card_idx]["format"] = fmt_type
            self._render_card_values(cards_list[card_idx])
            self._refresh_topbar(view_name, fmt_type)

    def _refresh_topbar(self, view_name: str, fmt_type: str = "hex"):
        tb_map = self.topbar_registry.get(view_name, {})
        for src_key, entry in tb_map.items():
            info = entry.get("info")
            if not info:
                continue
            val_str = self._format_value(info["value"], info["type"], fmt_type)
            matched = info.get("matched_label", "")
            suffix = f" ({matched})" if matched else ""
            entry["label_widget"].setText(f"{entry['title']}: {val_str}{suffix}")

    def _render_card_values(self, card_ui: dict):
        fmt_type = card_ui.get("format", "dec")
        inputs = card_ui.get("inputs", {})
        for r_info in card_ui.get("last_rows", []):
            r_key = r_info["row_key"]
            val = r_info.get("value")
            if val is None or r_key not in inputs:
                continue
            inputs[r_key].setText(
                self._format_value(val, r_info["type"], fmt_type, r_info.get("values_map", {}))
            )
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 6 ИЗ 6 — КОНЕЦ ФАЙЛА) ===
    @staticmethod
    def _format_value(value, f_type: str, fmt: str, values_map: dict = None) -> str:
        if isinstance(value, float):
            return f"{value:.4f}"
        if not isinstance(value, int):
            return str(value)

        f_type_clean = str(f_type).lower().strip()
        if ":" in f_type_clean:
            try:
                bit_len = int(f_type_clean.split(":")[1])
            except Exception:
                bit_len = 8
        else:
            if "8" in f_type_clean or "char" in f_type_clean:
                bit_len = 8
            elif "16" in f_type_clean or "short" in f_type_clean:
                bit_len = 16
            elif "64" in f_type_clean or "long long" in f_type_clean:
                bit_len = 64
            else:
                bit_len = 32

        if fmt == "hex":
            if bit_len <= 8:
                return f"0x{value & 0xFF:02X}"
            if bit_len <= 16:
                return f"0x{value & 0xFFFF:04X}"
            if bit_len <= 32:
                return f"0x{value & 0xFFFFFFFF:08X}"
            return f"0x{value & 0xFFFFFFFFFFFFFFFF:016X}"

        if fmt == "bin":
            if bit_len <= 8:
                return f"0b{value & ((1 << bit_len) - 1):0{bit_len}b}"
            if bit_len <= 16:
                v = value & 0xFFFF
                return f"0b{v >> 8:08b}_{v & 0xFF:08b}"
            v = value & 0xFFFFFFFF
            return f"0b{v >> 24:08b}_{v >> 16 & 0xFF:08b}_{v >> 8 & 0xFF:08b}_{v & 0xFF:08b}"

        is_unsigned = ("unsigned" in f_type_clean) or ("uint" in f_type_clean) or (":" in f_type_clean)
        dec_val = value
        if not is_unsigned:
            if "int8" in f_type_clean or "char" in f_type_clean:
                dec_val = value if value < 128 else value - 256
            elif "int16" in f_type_clean or "short" in f_type_clean:
                dec_val = value if value < 32768 else value - 65536
            elif "int32" in f_type_clean or f_type_clean in ("int", "long"):
                dec_val = value if value < 2147483648 else value - 4294967296
            elif "int64" in f_type_clean or "long long" in f_type_clean:
                dec_val = value if value < 9223372036854775808 else value - 18446744073709551616

        if values_map and dec_val in values_map:
            return f"{dec_val} ({values_map[dec_val]})"
        return str(dec_val)

# === ФАЙЛ: app/views/StructuresDisplayView.py (МЕТОД update_view_data ЦЕЛИКОМ) ===
    @pyqtSlot(str, dict)
    def update_view_data(self, view_name: str, unpacked_data: dict):
        items_dict = unpacked_data.get("items", {})

        # 1. Обновление верхней панели TopBar
        if view_name in self.topbar_registry:
            for src_key, entry in self.topbar_registry[view_name].items():
                if src_key in items_dict:
                    entry["info"] = items_dict[src_key]
            self._refresh_topbar(view_name, "hex")

        # 2. Обновление карточек Cards
        cards_list = self.cards_registry.get(view_name, [])
        visibility_changed = False

        for card_ui in cards_list:
            if not card_ui.get("visible", True):
                continue

            card_meta = card_ui["meta"]
            show_mode = card_ui["show_mode"]
            is_persistent = bool(card_meta.get("persistent", False))
            frame = card_ui["frame"]

            new_rows = self._resolve_card_rows_from_data(card_meta, unpacked_data)
            has_data = len(new_rows) > 0

            # Режим накопительной карточки (сохраняет старые значения между разными пакетами)
            if is_persistent:
                incoming_map = {r["row_key"]: r for r in new_rows}
                for existing_row in card_ui["last_rows"]:
                    rk = existing_row["row_key"]
                    if rk in incoming_map:
                        existing_row.update(incoming_map[rk])
                self._render_card_values(card_ui)
                continue

            # Режим карточки, появляющейся только при наличии данных
            if show_mode == "on_data":
                if frame.isVisible() != has_data:
                    frame.setVisible(has_data)
                    visibility_changed = True
                if not has_data:
                    continue

            # Если для show_mode == "always" в текущем пакете нет строк
            if not has_data and show_mode == "always":
                continue

            old_keys = [r["row_key"] for r in card_ui["last_rows"]]
            new_keys = [r["row_key"] for r in new_rows]

            if old_keys != new_keys:
                self._clear_grid_layout(card_ui["grid"])
                card_ui["inputs"] = self._populate_grid_rows(card_ui["grid"], new_rows)

            card_ui["last_rows"] = new_rows
            self._render_card_values(card_ui)

        if visibility_changed:
            self._adjust_window_size()
