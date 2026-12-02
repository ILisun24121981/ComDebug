# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 1 ИЗ 5) ===
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QScrollArea, QWidget, QFrame, QRadioButton, QButtonGroup, QPushButton
)
from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtCore import Qt, pyqtSlot


class StructuresDisplayView(QDialog):
    """
    Визуальный монитор декомпозиции данных (MVC View).
    Поддерживает 'visible', 'keep_rows', 'history_depth' (кнопки [-]/[+]),
    формат вывода (Dec/Hex/Bin) и автоподбор ширины столбцов без изменения размера окна.
    """

    MIN_CARD_WIDTH = 275
    MIN_LABEL_WIDTH = 85
    MIN_VAL_WIDTH = 60
    CARD_MARGINS_WIDTH = 20
    GRID_SPACING = 4

    def __init__(self, active_mappings: dict, view_definitions: dict, is_unsaved: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Монитор декомпозиции структур данных")

        self.view_definitions = view_definitions
        self.history_model = None

        self.topbar_registry = {}
        self.cards_registry = {}

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        self.topbar_frame = QFrame()
        self.topbar_frame.setStyleSheet("""
            QFrame { border: 1px solid #1D6477; border-radius: 4px; background-color: #E6F2F7; }
            QLabel { border: none; background: transparent; color: #123E4A; font-size: 12px; font-weight: bold; }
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
        self.unsaved_label.setStyleSheet("color: #D9534F; font-weight: bold; font-size: 12px; padding: 2px;")
        self.unsaved_label.setVisible(is_unsaved)
        main_layout.addWidget(self.unsaved_label)

        self._adjust_window_size()

    def set_history_model(self, history_model):
        self.history_model = history_model
        for view_name, cards_list in self.cards_registry.items():
            for card_ui in cards_list:
                self._render_card_values(view_name, card_ui)
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 2 ИЗ 5) ===
    def _create_card_frame(
        self,
        title_text: str,
        initial_depth: int,
        on_format_changed,
        on_depth_changed
    ) -> tuple[QFrame, QLabel, QGridLayout]:
        frame = QFrame()
        frame.setFixedWidth(self.MIN_CARD_WIDTH)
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
        frame_layout.setSpacing(4)

        title_lbl = QLabel(title_text)
        title_lbl.setStyleSheet("color: #1D6477; font-size: 12px; font-weight: bold; padding-bottom: 2px;")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setWordWrap(True)
        frame_layout.addWidget(title_lbl)

        controls_widget = QWidget()
        controls_widget.setStyleSheet("border: none; background: transparent;")
        controls_layout = QHBoxLayout(controls_widget)
        controls_layout.setContentsMargins(0, 0, 0, 2)
        controls_layout.setSpacing(6)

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

        controls_layout.addWidget(rb_dec)
        controls_layout.addWidget(rb_hex)
        controls_layout.addWidget(rb_bin)
        controls_layout.addStretch()

        lbl_hist = QLabel("История:")
        lbl_hist.setStyleSheet("color: #333333; font-weight: normal; font-size: 11px;")
        controls_layout.addWidget(lbl_hist)

        current_depth_val = [max(1, min(20, int(initial_depth)))]
        btn_style = (
            "QPushButton { border: 1px solid #999999; border-radius: 2px; background-color: #EAEAEA; "
            "color: #222222; font-weight: bold; font-size: 12px; padding: 0px; }"
            "QPushButton:hover { background-color: #D8E8EE; border-color: #1D6477; }"
            "QPushButton:pressed { background-color: #C5DCE4; }"
        )

        btn_minus = QPushButton("−")
        btn_minus.setFixedSize(20, 20)
        btn_minus.setStyleSheet(btn_style)

        lbl_depth_val = QLabel(str(current_depth_val[0]))
        lbl_depth_val.setFixedSize(24, 20)
        lbl_depth_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_depth_val.setStyleSheet(
            "border: 1px solid #B0B0B0; border-radius: 2px; background-color: #FFFFFF; "
            "color: #000000; font-family: monospace; font-size: 11px; font-weight: bold;"
        )

        btn_plus = QPushButton("+")
        btn_plus.setFixedSize(20, 20)
        btn_plus.setStyleSheet(btn_style)

        def update_depth(delta: int):
            new_val = max(1, min(20, current_depth_val[0] + delta))
            if new_val != current_depth_val[0]:
                current_depth_val[0] = new_val
                lbl_depth_val.setText(str(new_val))
                on_depth_changed(new_val)

        btn_minus.clicked.connect(lambda: update_depth(-1))
        btn_plus.clicked.connect(lambda: update_depth(1))

        controls_layout.addWidget(btn_minus)
        controls_layout.addWidget(lbl_depth_val)
        controls_layout.addWidget(btn_plus)
        frame_layout.addWidget(controls_widget)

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
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 3 ИЗ 5) ===
    @staticmethod
    def _clear_grid_layout(grid: QGridLayout):
        while grid.count():
            item = grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()

    def _recalculate_card_widths(self, card_ui: dict) -> bool:
        depth = max(1, int(card_ui.get("history_depth", 1)))
        lbl_widgets = card_ui.get("label_widgets", [])
        inputs_map = card_ui.get("inputs", {})

        lbl_metrics = QFontMetrics(QFont("Segoe UI", 9, QFont.Weight.Bold))
        val_metrics = QFontMetrics(QFont("monospace", 9))

        max_lbl_w = self.MIN_LABEL_WIDTH
        if depth > 1:
            max_lbl_w = max(max_lbl_w, lbl_metrics.horizontalAdvance("Параметр") + 10)
        for lbl in lbl_widgets:
            max_lbl_w = max(max_lbl_w, lbl_metrics.horizontalAdvance(lbl.text()) + 10)

        max_val_w = self.MIN_VAL_WIDTH
        for col_idx in range(depth):
            hdr_txt = "Тек." if col_idx == 0 else f"-{col_idx}"
            max_val_w = max(max_val_w, lbl_metrics.horizontalAdvance(hdr_txt) + 12)
        for edits_list in inputs_map.values():
            for edit in edits_list:
                max_val_w = max(max_val_w, val_metrics.horizontalAdvance(edit.text()) + 14)

        for lbl in lbl_widgets:
            lbl.setFixedWidth(max_lbl_w)
        for edits_list in inputs_map.values():
            for edit in edits_list:
                edit.setFixedWidth(max_val_w)

        grid_w = max_lbl_w + depth * max_val_w + depth * self.GRID_SPACING
        new_card_w = max(self.MIN_CARD_WIDTH, grid_w + self.CARD_MARGINS_WIDTH)

        frame = card_ui["frame"]
        if frame.width() != new_card_w:
            frame.setFixedWidth(new_card_w)
            return True
        return False

    def _populate_grid_rows(
        self,
        grid: QGridLayout,
        rows_meta: list[dict],
        history_depth: int = 1
    ) -> tuple[dict[str, list[QLineEdit]], list[QLabel]]:
        inputs_map = {}
        label_widgets = []
        depth = max(1, int(history_depth))

        if not rows_meta:
            empty_lbl = QLabel("Ожидание данных...")
            empty_lbl.setStyleSheet("color: #777777; font-style: italic; font-weight: normal;")
            grid.addWidget(empty_lbl, 0, 0, 1, depth + 1)
            return inputs_map, label_widgets

        row_offset = 0
        if depth > 1:
            hdr_param = QLabel("Параметр")
            hdr_param.setStyleSheet("color: #666666; font-size: 10px; font-weight: bold;")
            grid.addWidget(hdr_param, 0, 0)

            for col_idx in range(depth):
                col_title = "Тек." if col_idx == 0 else f"-{col_idx}"
                hdr_col = QLabel(col_title)
                hdr_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
                hdr_col.setStyleSheet(
                    "color: #1D6477; font-size: 10px; font-weight: bold;"
                    if col_idx == 0 else
                    "color: #777777; font-size: 10px; font-weight: normal;"
                )
                grid.addWidget(hdr_col, 0, col_idx + 1)
            row_offset = 1

        for idx, r_info in enumerate(rows_meta):
            grid_row = idx + row_offset
            row_key = r_info["row_key"]
            display_label = r_info["display_label"]
            is_bit = r_info.get("is_bit", False)

            lbl_name = QLabel(display_label)
            lbl_name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if is_bit:
                lbl_name.setStyleSheet("color: #1D6477; font-weight: normal; font-size: 11px;")
            grid.addWidget(lbl_name, grid_row, 0)
            label_widgets.append(lbl_name)

            row_edits = []
            for col_idx in range(depth):
                val_input = QLineEdit("—")
                val_input.setReadOnly(True)
                if col_idx == 0:
                    val_input.setStyleSheet(
                        "border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF; "
                        "color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;"
                    )
                else:
                    val_input.setStyleSheet(
                        "border: 1px solid #DCDCDC; border-radius: 1px; background-color: #F2F4F7; "
                        "color: #555555; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;"
                    )
                grid.addWidget(val_input, grid_row, col_idx + 1)
                row_edits.append(val_input)

            inputs_map[row_key] = row_edits

        return inputs_map, label_widgets
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 4 ИЗ 5) ===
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

            for card_idx, card_meta in enumerate(view_meta.get("cards", [])):
                if not isinstance(card_meta, dict):
                    continue
                c_label = str(card_meta.get("label", f"Карточка #{card_idx + 1}")).strip()
                show_mode = str(card_meta.get("show_mode", "always")).lower().strip()
                is_visible_cfg = bool(card_meta.get("visible", True))
                hist_depth = max(1, min(20, int(card_meta.get("history_depth", 1))))

                frame, title_lbl, grid = self._create_card_frame(
                    c_label.upper(),
                    hist_depth,
                    lambda fmt, v=view_name, idx=card_idx: self._handle_card_format_toggle(v, idx, fmt),
                    lambda d, v=view_name, idx=card_idx: self._handle_card_depth_changed(v, idx, d)
                )

                initial_rows = self._build_initial_card_rows(card_meta)
                inputs_map, label_widgets = self._populate_grid_rows(grid, initial_rows, hist_depth)

                is_initially_visible = is_visible_cfg and (show_mode != "on_data")
                frame.setVisible(is_initially_visible)

                card_entry = {
                    "card_idx": card_idx,
                    "meta": card_meta,
                    "base_label": c_label,
                    "show_mode": show_mode,
                    "visible": is_visible_cfg,
                    "history_depth": hist_depth,
                    "frame": frame,
                    "title_lbl": title_lbl,
                    "grid": grid,
                    "inputs": inputs_map,
                    "label_widgets": label_widgets,
                    "format": "dec",
                    "last_rows": initial_rows
                }
                self._recalculate_card_widths(card_entry)
                self.cards_registry[view_name].append(card_entry)
                self.horizontal_layout.addWidget(frame)

        if self.topbar_frame.isVisible():
            self.topbar_layout.addStretch()

    @staticmethod
    def _build_initial_card_rows(card_meta: dict) -> list[dict]:
        rows = []
        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue
            if "field" in item:
                f_name = str(item["field"]).strip()
                disp = str(item.get("label") or f_name).strip()
                rows.append({
                    "row_key": f"fld_{idx}_{f_name}",
                    "param_name": f_name,
                    "display_label": disp,
                    "value": None,
                    "type": "uint32_t",
                    "values_map": {},
                    "is_bit": False
                })
        return rows

    @staticmethod
    def _resolve_card_rows_from_data(card_meta: dict, unpacked_data: dict) -> list[dict]:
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
                        "param_name": f_name,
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
                            "param_name": bf_name,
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
                            "param_name": f_name,
                            "display_label": f_name,
                            "value": f_info["value"],
                            "type": f_info["type"],
                            "values_map": f_info.get("values_map", {}),
                            "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                        })

        return rows
# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 5 ИЗ 5 — КОНЕЦ ФАЙЛА) ===
    def _adjust_window_size(self):
        visible_widths = []
        for i in range(self.horizontal_layout.count()):
            item = self.horizontal_layout.itemAt(i)
            w = item.widget() if item else None
            if w and isinstance(w, QFrame) and not w.isHidden():
                visible_widths.append(w.width())

        if not visible_widths:
            self.setMinimumSize(320, 160)
            self.resize(450, 220)
            return

        spacing = 12
        margins_and_scrollbar = 52
        target_width = sum(visible_widths) + (len(visible_widths) - 1) * spacing + margins_and_scrollbar

        screen = self.screen() or (self.parent().screen() if self.parent() else None)
        max_screen_width = int(screen.availableGeometry().width() * 0.92) if screen else 1600
        final_width = min(target_width, max_screen_width)

        self.setMinimumSize(340, 350)
        self.resize(final_width, 520)

    def _handle_card_format_toggle(self, view_name: str, card_idx: int, fmt_type: str):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            cards_list[card_idx]["format"] = fmt_type
            self._render_card_values(view_name, cards_list[card_idx])
            self._refresh_topbar(view_name, fmt_type)

    def _handle_card_depth_changed(self, view_name: str, card_idx: int, new_depth: int):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["history_depth"] = new_depth

            if self.history_model and new_depth > self.history_model.max_depth:
                self.history_model.set_max_depth(new_depth)

            self._clear_grid_layout(card_ui["grid"])
            inputs_map, label_widgets = self._populate_grid_rows(card_ui["grid"], card_ui["last_rows"], new_depth)
            card_ui["inputs"] = inputs_map
            card_ui["label_widgets"] = label_widgets

            self._render_card_values(view_name, card_ui)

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

    def _render_card_values(self, view_name: str, card_ui: dict) -> bool:
        fmt_type = card_ui.get("format", "dec")
        depth = card_ui.get("history_depth", 1)
        inputs = card_ui.get("inputs", {})
        is_persistent = bool(card_ui["meta"].get("persistent", False))
        card_idx = card_ui.get("card_idx", 0)

        for r_info in card_ui.get("last_rows", []):
            r_key = r_info["row_key"]
            p_name = r_info.get("param_name", "")
            edits_list = inputs.get(r_key, [])
            if not edits_list:
                continue

            hist_values = []
            if self.history_model and p_name:
                hist_values = self.history_model.get_history(
                    view_name, p_name, depth, persistent=is_persistent, card_idx=card_idx
                )
            elif r_info.get("value") is not None:
                hist_values = [r_info["value"]]

            for col_idx, edit_widget in enumerate(edits_list):
                if col_idx < len(hist_values) and hist_values[col_idx] is not None:
                    formatted = self._format_value(
                        hist_values[col_idx],
                        r_info["type"],
                        fmt_type,
                        r_info.get("values_map", {})
                    )
                    edit_widget.setText(formatted)
                else:
                    edit_widget.setText("—")

        return self._recalculate_card_widths(card_ui)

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

    @pyqtSlot(str, dict)
    def update_view_data(self, view_name: str, unpacked_data: dict):
        items_dict = unpacked_data.get("items", {})

        if view_name in self.topbar_registry:
            for src_key, entry in self.topbar_registry[view_name].items():
                if src_key in items_dict:
                    entry["info"] = items_dict[src_key]
            self._refresh_topbar(view_name, "hex")

        cards_list = self.cards_registry.get(view_name, [])

        for card_ui in cards_list:
            if not card_ui.get("visible", True):
                continue

            card_meta = card_ui["meta"]
            show_mode = card_ui["show_mode"]
            is_persistent = bool(card_meta.get("persistent", False))
            keep_rows = bool(card_meta.get("keep_rows", False))
            depth = card_ui.get("history_depth", 1)
            card_idx = card_ui.get("card_idx", 0)
            frame = card_ui["frame"]

            new_rows = self._resolve_card_rows_from_data(card_meta, unpacked_data)
            has_data = len(new_rows) > 0

            if is_persistent:
                incoming_map = {r["row_key"]: r for r in new_rows}
                for existing_row in card_ui["last_rows"]:
                    rk = existing_row["row_key"]
                    if rk in incoming_map:
                        existing_row.update(incoming_map[rk])
                self._render_card_values(view_name, card_ui)
                continue

            if show_mode == "on_data":
                if frame.isVisible() != has_data:
                    frame.setVisible(has_data)
                if not has_data:
                    continue

            if not has_data and show_mode == "always":
                continue

            if self.history_model and has_data:
                values_by_param = {r["param_name"]: r["value"] for r in new_rows}
                self.history_model.record_card_frame(view_name, card_idx, values_by_param)

            if keep_rows:
                merged_rows = list(card_ui["last_rows"])
                existing_keys = {r["row_key"] for r in merged_rows}
                for r in new_rows:
                    if r["row_key"] not in existing_keys:
                        merged_rows.append(r)
                        existing_keys.add(r["row_key"])
                effective_rows = merged_rows
            else:
                effective_rows = new_rows

            old_keys = [r["row_key"] for r in card_ui["last_rows"]]
            new_keys = [r["row_key"] for r in effective_rows]

            if old_keys != new_keys:
                self._clear_grid_layout(card_ui["grid"])
                inputs_map, label_widgets = self._populate_grid_rows(card_ui["grid"], effective_rows, depth)
                card_ui["inputs"] = inputs_map
                card_ui["label_widgets"] = label_widgets

            card_ui["last_rows"] = effective_rows
            self._render_card_values(view_name, card_ui)
