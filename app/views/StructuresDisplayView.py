# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 1 ИЗ 2) ===
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QMenu, QWidgetAction,
    QCheckBox, QLabel, QScrollArea, QWidget, QFrame, QPushButton, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSlot, pyqtSignal
from app.models.managers.LogManager import LogManager
from app.models.StructureViewMapper import StructureViewMapper
from app.views.structures_display import (
    DescriptionTooltipPopup,
    CardLogNameDialog,
    CardLogSelectionDialog,
    StructureCardWidget,
)


class StructuresDisplayView(QWidget):
    """
    Визуальный монитор декомпозиции данных (MVC View).
    Управляет TopBar, левой док-панелью свернутых карточек, порядком карточек
    и централизованной записью логов.
    """

    save_ui_state_requested = pyqtSignal(dict)

    def __init__(
        self,
        active_mappings: dict,
        view_definitions: dict,
        is_unsaved: bool = False,
        parent=None,
        all_structures: dict = None,
        log_manager: LogManager = None,
        saved_ui_state: dict = None
    ):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        self.view_definitions = view_definitions
        self.all_structures = all_structures or {}
        self.saved_ui_state = saved_ui_state if isinstance(saved_ui_state, dict) else {}
        self.history_model = None
        self.card_log_manager = log_manager if log_manager is not None else LogManager()
        self.is_global_logging = False
        self._active_log_prefix = ""

        self.topbar_registry: dict[str, dict] = {}
        self.cards_registry: dict[str, list[StructureCardWidget]] = {}
        self._ordered_cards: list[StructureCardWidget] = []

        self.setWindowTitle(self._resolve_window_title(active_mappings, view_definitions))

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        top_row_layout = QHBoxLayout()
        top_row_layout.setContentsMargins(0, 0, 0, 0)
        top_row_layout.setSpacing(8)

        self.btn_view_menu = QPushButton("⋮", self)
        self.btn_view_menu.setFixedSize(26, 26)
        self.btn_view_menu.setToolTip("Настройки отображения и записи логов")
        self.btn_view_menu.setStyleSheet(
            "QPushButton { border: 1px solid #1D6477; border-radius: 4px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 15px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #123E4A; }"
        )
        self.btn_view_menu.clicked.connect(self._open_view_settings_menu)
        top_row_layout.addWidget(self.btn_view_menu, 0, Qt.AlignmentFlag.AlignVCenter)

        self.topbar_frame = QFrame(self)
        self.topbar_frame.setStyleSheet("""
            QFrame { border: 1px solid #1D6477; border-radius: 4px; background-color: #E6F2F7; }
            QLabel { border: none; background: transparent; color: #123E4A; font-size: 12px; font-weight: bold; }
        """)
        self.topbar_layout = QHBoxLayout(self.topbar_frame)
        self.topbar_layout.setContentsMargins(10, 5, 10, 5)
        self.topbar_layout.setSpacing(14)

        top_row_layout.addWidget(self.topbar_frame, stretch=1)
        main_layout.addLayout(top_row_layout)

        workspace_widget = QWidget(self)
        workspace_layout = QHBoxLayout(workspace_widget)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(8)

        self.collapsed_dock = QWidget(workspace_widget)
        self.collapsed_dock.setStyleSheet("background: transparent;")
        self.collapsed_dock_layout = QGridLayout(self.collapsed_dock)
        self.collapsed_dock_layout.setContentsMargins(0, 5, 0, 5)
        self.collapsed_dock_layout.setSpacing(6)
        self.collapsed_dock_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.collapsed_dock.setVisible(False)
        workspace_layout.addWidget(self.collapsed_dock)

        self.scroll_area = QScrollArea(workspace_widget)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: none; background-color: #EAEAEA;")

        self.scroll_content_widget = QWidget(self.scroll_area)
        self.horizontal_layout = QHBoxLayout(self.scroll_content_widget)
        self.horizontal_layout.setContentsMargins(5, 5, 5, 5)
        self.horizontal_layout.setSpacing(12)
        self.horizontal_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        self._build_all_views(active_mappings, view_definitions)

        self.scroll_area.setWidget(self.scroll_content_widget)
        workspace_layout.addWidget(self.scroll_area, stretch=1)
        main_layout.addWidget(workspace_widget, stretch=1)

        self.unsaved_label = QLabel("Данный шаблон отображения не сохранен", self)
        self.unsaved_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.unsaved_label.setStyleSheet("color: #D9534F; font-weight: bold; font-size: 12px; padding: 2px;")
        self.unsaved_label.setVisible(is_unsaved)
        main_layout.addWidget(self.unsaved_label)

        self._relayout_cards()
        self._adjust_window_size()

    @staticmethod
    def _resolve_window_title(active_mappings: dict, view_definitions: dict) -> str:
        used_views = sorted(set(active_mappings.values()))
        titles = []
        for v_key in used_views:
            v_meta = view_definitions.get(v_key, {})
            custom_name = str(v_meta.get("view_name", "")).strip()
            if custom_name and custom_name not in titles:
                titles.append(custom_name)
        if titles:
            return " — ".join(titles)
        return "Монитор декомпозиции структур данных"

    def collect_current_ui_state(self) -> dict:
        cards_order = []
        cards_state = {}
        for card in self._ordered_cards:
            cards_order.append(card.state_key)
            cards_state[card.state_key] = card.export_ui_state()
        return {
            "cards_order": cards_order,
            "cards": cards_state
        }

    def _handle_save_display_state_clicked(self, menu: QMenu):
        menu.close()
        state = self.collect_current_ui_state()
        self.saved_ui_state = state
        self.save_ui_state_requested.emit(state)

    def _open_view_settings_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                border: 1px solid #999999;
                padding: 4px;
                font-size: 11px;
                color: #000000;
            }
        """)

        box = QWidget(menu)
        vbox = QVBoxLayout(box)
        vbox.setContentsMargins(10, 6, 10, 6)
        vbox.setSpacing(8)

        chk_log = QCheckBox("Запись лога", box)
        chk_log.setChecked(self.is_global_logging)
        chk_log.setStyleSheet("QCheckBox { color: #000000; font-size: 11px; font-weight: bold; spacing: 6px; }")
        chk_log.toggled.connect(
            lambda checked, cb=chk_log, m=menu: self._handle_global_logging_toggle(checked, cb, m)
        )
        vbox.addWidget(chk_log)

        btn_save_view = QPushButton("Сохранить настройки", box)
        btn_save_view.setStyleSheet(
            "QPushButton { background-color: #1D6477; color: #FFFFFF; font-weight: bold; "
            "border-radius: 3px; padding: 5px 10px; font-size: 11px; }"
            "QPushButton:hover { background-color: #154B59; }"
        )
        btn_save_view.clicked.connect(lambda: self._handle_save_display_state_clicked(menu))
        vbox.addWidget(btn_save_view)

        act = QWidgetAction(menu)
        act.setDefaultWidget(box)
        menu.addAction(act)

        pos = self.btn_view_menu.mapToGlobal(self.btn_view_menu.rect().bottomLeft())
        menu.exec(pos)

    def _stop_all_cards_logging(self):
        self.is_global_logging = False
        self._active_log_prefix = ""
        for card in self._ordered_cards:
            card.stop_logging()

    def _handle_global_logging_toggle(self, enabled: bool, checkbox: QCheckBox, menu: QMenu):
        menu.close()
        visible_cards = [c for c in self._ordered_cards if c.is_visible_cfg]
        if not visible_cards:
            self._stop_all_cards_logging()
            return

        if self.is_global_logging and not enabled:
            select_dlg = CardLogSelectionDialog(visible_cards, is_editing_active=True, parent=self)
            if select_dlg.exec() != QDialog.DialogCode.Accepted:
                return

            started_any = False
            for card in self._ordered_cards:
                if card not in select_dlg.selected_cards:
                    card.stop_logging()
                    continue
                if card.is_logging and card.log_file_path:
                    started_any = True
                    continue

                base_filename, _ = self.card_log_manager.prepare_card_log_naming(card.view_name, card.base_label)
                log_path = self.card_log_manager.build_card_log_path(base_filename, self._active_log_prefix)
                if card.start_logging(log_path, self.card_log_manager):
                    started_any = True

            self.is_global_logging = started_any
            if not started_any:
                self._active_log_prefix = ""
            return

        if not enabled:
            self._stop_all_cards_logging()
            return

        min_max_prefix = 255
        sample_base_name = ""
        for card in visible_cards:
            b_name, max_len = self.card_log_manager.prepare_card_log_naming(card.view_name, card.base_label)
            if max_len < min_max_prefix:
                min_max_prefix = max_len
                sample_base_name = b_name

        name_dlg = CardLogNameDialog(sample_base_name, min_max_prefix, parent=self)
        name_dlg.exec()

        if name_dlg.was_cancelled:
            self._stop_all_cards_logging()
            return

        chosen_prefix = name_dlg.user_prefix

        select_dlg = CardLogSelectionDialog(visible_cards, is_editing_active=False, parent=self)
        if select_dlg.exec() != QDialog.DialogCode.Accepted or not select_dlg.selected_cards:
            self._stop_all_cards_logging()
            return

        started_any = False
        for card in self._ordered_cards:
            if card not in select_dlg.selected_cards:
                card.stop_logging()
                continue

            base_filename, _ = self.card_log_manager.prepare_card_log_naming(card.view_name, card.base_label)
            log_path = self.card_log_manager.build_card_log_path(base_filename, chosen_prefix)
            if not card.start_logging(log_path, self.card_log_manager):
                QMessageBox.critical(self, "Ошибка записи лога", f"Не удалось создать файл:\n{log_path}")
                continue
            started_any = True

        self.is_global_logging = started_any
        self._active_log_prefix = chosen_prefix if started_any else ""
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_cards()

    def closeEvent(self, event):
        DescriptionTooltipPopup.hide_tooltip()
        self._stop_all_cards_logging()
        super().closeEvent(event)

    def set_history_model(self, history_model):
        self.history_model = history_model
        max_needed_depth = max(
            (c.history_depth for c in self._ordered_cards),
            default=1
        )
        if self.history_model and max_needed_depth > self.history_model.max_depth:
            self.history_model.set_max_depth(max_needed_depth)

        for card in self._ordered_cards:
            card.set_history_model(history_model)
            card.render_values()

    def mark_as_saved(self, protocol_name: str = "", pattern_name: str = ""):
        if hasattr(self, "unsaved_label"):
            self.unsaved_label.setVisible(False)

    def _get_screen_available_width(self) -> int:
        screen = self.screen() or (self.parent().screen() if self.parent() else None)
        if screen is not None:
            return max(400, int(screen.availableGeometry().width()))
        return 1600

    def _get_window_chrome_overhead_width(self) -> int:
        has_collapsed = any(
            c.is_effectively_active and c.collapsed
            for c in self._ordered_cards
        )
        if has_collapsed:
            dock_hint_w = max(StructureCardWidget.COLLAPSED_CARD_WIDTH, self.collapsed_dock.sizeHint().width())
            dock_w = dock_hint_w + 8
        else:
            dock_w = 0
        return 52 + dock_w

    def _compute_max_card_viewport_width(self, fixed_part_w: int, margins_w: int) -> int:
        max_screen_w = self._get_screen_available_width()
        overhead_w = self._get_window_chrome_overhead_width()
        return max(
            StructureCardWidget.MIN_CARD_WIDTH,
            fixed_part_w + margins_w + 24,
            max_screen_w - overhead_w - 12
        )

    def _sync_window_width_on_history_change(self, changed_card: StructureCardWidget = None):
        max_screen_w = self._get_screen_available_width()
        overhead_w = self._get_window_chrome_overhead_width()
        spacing = self.horizontal_layout.spacing()

        expanded_cards = [
            c for c in self._ordered_cards
            if c.is_effectively_active and not c.collapsed
        ]

        if not expanded_cards:
            if self.collapsed_dock.isVisible():
                dock_hint_w = max(StructureCardWidget.COLLAPSED_CARD_WIDTH, self.collapsed_dock.sizeHint().width())
                target_w = min(max_screen_w, max(320, dock_hint_w + 56))
                self.resize(target_w, self.height())
            return

        if changed_card is not None and changed_card in expanded_cards:
            changed_card.recalculate_widths(cap_to_viewport=True)

        total_cards_w = (
            sum(c.minimumWidth() for c in expanded_cards)
            + max(0, len(expanded_cards) - 1) * spacing
        )
        desired_win_w = total_cards_w + overhead_w
        final_win_w = min(desired_win_w, max_screen_w)

        if self.width() != final_win_w:
            self.resize(final_win_w, self.height())

    def _build_all_views(self, active_mappings: dict, view_definitions: dict):
        used_view_names = set(active_mappings.values())
        if not used_view_names:
            empty_lbl = QLabel(
                "В текущей конфигурации отображения нет назначенных представлений View.",
                self.scroll_content_widget
            )
            empty_lbl.setStyleSheet("color: #666666; font-style: italic; font-size: 13px;")
            self.horizontal_layout.addWidget(empty_lbl)
            self.topbar_layout.addStretch()
            return

        saved_cards_map = (
            self.saved_ui_state.get("cards", {})
            if isinstance(self.saved_ui_state.get("cards"), dict)
            else {}
        )
        saved_order = (
            self.saved_ui_state.get("cards_order", [])
            if isinstance(self.saved_ui_state.get("cards_order"), list)
            else []
        )

        for view_name in sorted(used_view_names):
            if view_name not in view_definitions:
                continue

            view_meta = view_definitions[view_name]
            target_struct_name = view_meta.get("target_structure") or view_name
            self.topbar_registry[view_name] = {}
            self.cards_registry[view_name] = []

            struct_palette = {}
            if target_struct_name:
                _, _, _, struct_palette = StructureViewMapper.collect_schema_for_structure(
                    target_struct_name, self.all_structures
                )
            combined_palette = dict(struct_palette)
            if isinstance(view_meta.get("colors"), dict):
                combined_palette.update(view_meta["colors"])

            for tb_item in view_meta.get("top_bar", []):
                if not isinstance(tb_item, dict):
                    continue
                src = str(tb_item.get("source", "")).strip()
                if not src:
                    continue
                title = str(tb_item.get("label") or src).strip()
                tb_fmt = str(tb_item.get("format", "hex")).lower().strip()
                lbl = QLabel(f"{title}: —", self.topbar_frame)
                self.topbar_layout.addWidget(lbl)
                self.topbar_registry[view_name][src] = {
                    "label_widget": lbl,
                    "title": title,
                    "format": tb_fmt,
                    "info": None
                }

            for card_idx, card_meta in enumerate(view_meta.get("cards", [])):
                if not isinstance(card_meta, dict):
                    continue
                c_label = str(card_meta.get("label", f"Карточка #{card_idx + 1}")).strip()
                state_key = f"{view_name}::{c_label}"
                persisted_cfg = saved_cards_map.get(state_key, {})

                card = StructureCardWidget(
                    view_name=view_name,
                    card_idx=card_idx,
                    card_meta=card_meta,
                    target_struct_name=target_struct_name,
                    all_structures=self.all_structures,
                    combined_palette=combined_palette,
                    persisted_cfg=persisted_cfg,
                    collapsed_dock_parent=self.collapsed_dock,
                    get_max_card_viewport_width_fn=self._compute_max_card_viewport_width,
                    parent=self.scroll_content_widget
                )

                card.collapse_toggled.connect(self._on_card_collapse_toggled)
                card.history_expand_toggled.connect(self._sync_window_width_on_history_change)
                card.depth_changed.connect(self._sync_window_width_on_history_change)
                card.manual_resized.connect(lambda _: self._sync_window_width_on_history_change())
                card.width_reset_requested.connect(lambda _: self._sync_window_width_on_history_change())
                card.visibility_changed.connect(lambda _: self._relayout_cards())
                card.drag_moved.connect(self._on_card_drag_move)

                self.cards_registry[view_name].append(card)
                self._ordered_cards.append(card)
                self.horizontal_layout.addWidget(card, 0, Qt.AlignmentFlag.AlignTop)

        if saved_order:
            order_index = {key: idx for idx, key in enumerate(saved_order)}
            fallback_base = len(saved_order)
            self._ordered_cards.sort(
                key=lambda c: order_index.get(c.state_key, fallback_base)
            )

        self.topbar_layout.addStretch()

    def _on_card_collapse_toggled(self, card: StructureCardWidget):
        self._relayout_cards()
        self._sync_window_width_on_history_change()

    def _on_card_drag_move(self, card: StructureCardWidget, global_x: int):
        if card not in self._ordered_cards:
            return

        visible_expanded = [
            c for c in self._ordered_cards
            if c.is_effectively_active and not c.collapsed
        ]
        if len(visible_expanded) < 2 or card not in visible_expanded:
            return

        vis_idx = visible_expanded.index(card)
        swapped = False

        if vis_idx > 0:
            left_card = visible_expanded[vis_idx - 1]
            left_center_x = left_card.mapToGlobal(left_card.rect().center()).x()
            if global_x < left_center_x:
                i1 = self._ordered_cards.index(card)
                i2 = self._ordered_cards.index(left_card)
                self._ordered_cards[i1], self._ordered_cards[i2] = self._ordered_cards[i2], self._ordered_cards[i1]
                swapped = True

        if not swapped and vis_idx < len(visible_expanded) - 1:
            right_card = visible_expanded[vis_idx + 1]
            right_center_x = right_card.mapToGlobal(right_card.rect().center()).x()
            if global_x > right_center_x:
                i1 = self._ordered_cards.index(card)
                i2 = self._ordered_cards.index(right_card)
                self._ordered_cards[i1], self._ordered_cards[i2] = self._ordered_cards[i2], self._ordered_cards[i1]
                swapped = True

        if swapped:
            self._relayout_cards()

    def _relayout_cards(self):
        while self.collapsed_dock_layout.count():
            item = self.collapsed_dock_layout.takeAt(0)
            if item.widget():
                item.widget().setVisible(False)

        while self.horizontal_layout.count():
            item = self.horizontal_layout.takeAt(0)
            if item.widget():
                item.widget().setVisible(False)

        avail_h = max(120, self.scroll_area.viewport().height() - 10)
        spacing = self.collapsed_dock_layout.spacing()

        col = 0
        row = 0
        curr_col_h = 0
        has_collapsed = False

        for card in self._ordered_cards:
            tab = card.collapsed_tab
            if not card.is_effectively_active:
                card.setVisible(False)
                tab.setVisible(False)
                continue

            if card.collapsed:
                card.setVisible(False)
                tab_h = tab.height()

                if row > 0 and (curr_col_h + spacing + tab_h > avail_h):
                    col += 1
                    row = 0
                    curr_col_h = 0

                self.collapsed_dock_layout.addWidget(tab, row, col, Qt.AlignmentFlag.AlignTop)
                tab.setVisible(True)
                curr_col_h += (spacing if row > 0 else 0) + tab_h
                row += 1
                has_collapsed = True
            else:
                tab.setVisible(False)
                self.horizontal_layout.addWidget(card, 0, Qt.AlignmentFlag.AlignTop)
                card.setVisible(True)

        self.horizontal_layout.addStretch()
        self.collapsed_dock.setVisible(has_collapsed)

    def _adjust_window_size(self):
        expanded_widths = [
            c.minimumWidth() for c in self._ordered_cards
            if c.is_effectively_active and not c.collapsed
        ]

        max_screen_width = self._get_screen_available_width()
        overhead_w = self._get_window_chrome_overhead_width()

        if not expanded_widths:
            if self.collapsed_dock.isVisible():
                dock_hint_w = max(StructureCardWidget.COLLAPSED_CARD_WIDTH, self.collapsed_dock.sizeHint().width())
                target_w = min(max_screen_width, max(320, dock_hint_w + 56))
                self.setMinimumSize(320, 220)
                self.resize(target_w, 520)
            else:
                self.setMinimumSize(320, 160)
                self.resize(450, 220)
            return

        spacing = self.horizontal_layout.spacing()
        target_width = sum(expanded_widths) + (len(expanded_widths) - 1) * spacing + overhead_w
        final_width = min(target_width, max_screen_width)

        self.setMinimumSize(340, 350)
        self.resize(final_width, 520)

    def _refresh_topbar(self, view_name: str):
        tb_map = self.topbar_registry.get(view_name, {})
        for src_key, entry in tb_map.items():
            info = entry.get("info")
            if not info:
                continue
            item_fmt = entry.get("format", "hex")
            val_str = StructureViewMapper.format_value(info["value"], info["type"], item_fmt)
            matched = info.get("matched_label", "")
            suffix = f" ({matched})" if matched else ""
            entry["label_widget"].setText(f"{entry['title']}: {val_str}{suffix}")

    @pyqtSlot(str, dict)
    def update_view_data(self, view_name: str, unpacked_data: dict):
        items_dict = unpacked_data.get("items", {})
        unpacked_palette = unpacked_data.get("colors")

        if view_name in self.topbar_registry:
            for src_key, entry in self.topbar_registry[view_name].items():
                if src_key in items_dict:
                    entry["info"] = items_dict[src_key]
            self._refresh_topbar(view_name)

        for card in self.cards_registry.get(view_name, []):
            card.apply_packet_data(unpacked_data, unpacked_palette, self.card_log_manager)
