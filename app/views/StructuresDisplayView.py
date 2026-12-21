# === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 1 ИЗ 10) ===
import datetime
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QMenu, QWidgetAction, QCheckBox,
    QLabel, QPlainTextEdit, QScrollArea, QWidget, QFrame, QPushButton, QRadioButton,
    QButtonGroup, QSizePolicy, QMessageBox
)
from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtCore import Qt, pyqtSlot, pyqtSignal
from app.models.managers.LogManager import LogManager
from app.models.StructureViewMapper import StructureViewMapper
from app.views.structures_display import (
    DraggableCardTitleLabel,
    ValueCellLabel,
    VerticalLabel,
    CardResizeGrip,
    RepeatTextResizeGrip,
    DescriptionTooltipPopup,
    ParamDescriptionLabel,
    CardLogNameDialog,
    CardLogSelectionDialog,
)


class StructuresDisplayView(QWidget):
    """
    Визуальный монитор декомпозиции данных (MVC View).
    Поддерживает 'View_Name', 'all_data', 'sync_history', индивидуальные форматы в TopBar,
    описания 'description', подсветку названий 'color' и 'colors', централизованную запись логов,
    сохранение состояния карточек, левую док-панель и прокрутку истории.
    """

    save_ui_state_requested = pyqtSignal(dict)

    MIN_CARD_WIDTH = 220
    COLLAPSED_CARD_WIDTH = 34
    MIN_LABEL_WIDTH = 85
    MIN_VAL_WIDTH = 60
    CARD_MARGINS_WIDTH = 22
    GRID_SPACING = 4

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

        self.topbar_registry = {}
        self.cards_registry = {}
        self._ordered_cards = []

        self.setWindowTitle(self._resolve_window_title(active_mappings, view_definitions))

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # Верхний ряд: кнопка настроек отображения (слева вне рамки TopBar) + сам TopBar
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
        """Формирует заголовок окна из поля 'View_Name' активных представлений."""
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

    @staticmethod
    def _make_card_state_key(view_name: str, base_label: str) -> str:
        return f"{view_name}::{base_label}"

    def collect_current_ui_state(self) -> dict:
        """Собирает текущие настройки всех карточек для сохранения в шаблон отображения."""
        cards_order = []
        cards_state = {}

        for card_ui in self._ordered_cards:
            key = self._make_card_state_key(card_ui["view_name"], card_ui["base_label"])
            cards_order.append(key)

            repeat_heights = {}
            for rw in card_ui.get("repeat_widgets", []):
                if rw.get("manual_height") is not None:
                    repeat_heights[rw["block_id"]] = int(rw["manual_height"])

            entry = {
                "collapsed": bool(card_ui.get("collapsed", False)),
                "history_depth": max(1, min(20, int(card_ui.get("history_depth", 1)))),
                "sync_history": bool(card_ui.get("sync_history", False)),
                "format": str(card_ui.get("format", "dec")),
                "history_expanded": bool(card_ui.get("history_expanded", False)),
            }
            if card_ui.get("manual_card_width") is not None:
                entry["manual_card_width"] = int(card_ui["manual_card_width"])
            if repeat_heights:
                entry["repeat_heights"] = repeat_heights

            cards_state[key] = entry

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
        """Меню отображения (кнопка ⋮ в левом верхнем углу окна)."""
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
        for card_ui in self._ordered_cards:
            card_ui["is_logging"] = False
            card_ui["log_file_path"] = None
            card_ui["log_headers"] = []
            card_ui["title_lbl"].setText(card_ui["base_label"].upper())
            self._recalculate_card_widths(card_ui)

    def _handle_global_logging_toggle(self, enabled: bool, checkbox: QCheckBox, menu: QMenu):
        menu.close()
        visible_cards = [c for c in self._ordered_cards if c.get("visible", True)]
        if not visible_cards:
            self._stop_all_cards_logging()
            return

        if self.is_global_logging and not enabled:
            select_dlg = CardLogSelectionDialog(visible_cards, is_editing_active=True, parent=self)
            if select_dlg.exec() != QDialog.DialogCode.Accepted:
                return

            started_any = False
            for card_ui in self._ordered_cards:
                if card_ui not in select_dlg.selected_cards:
                    card_ui["is_logging"] = False
                    card_ui["log_file_path"] = None
                    card_ui["log_headers"] = []
                    card_ui["title_lbl"].setText(card_ui["base_label"].upper())
                    self._recalculate_card_widths(card_ui)
                    continue

                if card_ui.get("is_logging") and card_ui.get("log_file_path"):
                    started_any = True
                    continue

                v_name = card_ui.get("view_name", "View")
                base_filename, _ = self.card_log_manager.prepare_card_log_naming(v_name, card_ui["base_label"])
                log_path = self.card_log_manager.build_card_log_path(base_filename, self._active_log_prefix)
                last_rows = card_ui.get("last_rows", [])
                headers = [r.get("display_label") or r.get("param_name", "") for r in last_rows]
                if headers and not self.card_log_manager.write_card_log_header(log_path, headers):
                    continue

                card_ui["is_logging"] = True
                card_ui["log_file_path"] = log_path
                card_ui["log_headers"] = list(headers)
                card_ui["title_lbl"].setText(
                    f"{card_ui['base_label'].upper()} <span style='color:#D9534F;'>● REC</span>")
                self._recalculate_card_widths(card_ui)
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
        for card_ui in visible_cards:
            v_name = card_ui.get("view_name", "View")
            b_name, max_len = self.card_log_manager.prepare_card_log_naming(v_name, card_ui["base_label"])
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
        for card_ui in self._ordered_cards:
            if card_ui not in select_dlg.selected_cards:
                card_ui["is_logging"] = False
                card_ui["log_file_path"] = None
                card_ui["log_headers"] = []
                card_ui["title_lbl"].setText(card_ui["base_label"].upper())
                continue

            v_name = card_ui.get("view_name", "View")
            base_filename, _ = self.card_log_manager.prepare_card_log_naming(v_name, card_ui["base_label"])
            log_path = self.card_log_manager.build_card_log_path(base_filename, chosen_prefix)

            last_rows = card_ui.get("last_rows", [])
            headers = [r.get("display_label") or r.get("param_name", "") for r in last_rows]

            if headers:
                if not self.card_log_manager.write_card_log_header(log_path, headers):
                    QMessageBox.critical(self, "Ошибка записи лога", f"Не удалось создать файл:\n{log_path}")
                    continue

            card_ui["is_logging"] = True
            card_ui["log_file_path"] = log_path
            card_ui["log_headers"] = list(headers)
            card_ui["title_lbl"].setText(
                f"{card_ui['base_label'].upper()} <span style='color:#D9534F;'>● REC</span>")
            self._recalculate_card_widths(card_ui)
            started_any = True

        self.is_global_logging = started_any
        self._active_log_prefix = chosen_prefix if started_any else ""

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
            (c.get("history_depth", 1) for c in self._ordered_cards),
            default=1
        )
        if self.history_model and max_needed_depth > self.history_model.max_depth:
            self.history_model.set_max_depth(max_needed_depth)

        for view_name, cards_list in self.cards_registry.items():
            for card_ui in cards_list:
                self._render_card_values(view_name, card_ui)

    def mark_as_saved(self, protocol_name: str = "", pattern_name: str = ""):
        """Скрывает предупреждение о несохранённом шаблоне после сохранения конфигурации."""
        if hasattr(self, "unsaved_label"):
            self.unsaved_label.setVisible(False)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 2 ИЗ 10) ===
    def _create_card_frame(
        self,
        title_text: str,
        on_collapse_toggled,
        on_menu_requested,
        on_expand_history_toggled,
        on_manual_resized
    ) -> tuple[QFrame, DraggableCardTitleLabel, dict]:
        btn_style = (
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 11px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )

        frame = QFrame(self.scroll_content_widget)
        frame.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        frame.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
        """)

        outer_layout = QHBoxLayout(frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        content_container = QWidget(frame)
        content_container.setStyleSheet("border: none; background: transparent;")
        frame_layout = QVBoxLayout(content_container)
        frame_layout.setContentsMargins(4, 6, 4, 6)
        frame_layout.setSpacing(4)
        frame_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        header_widget = QWidget(content_container)
        header_widget.setStyleSheet("border: none; background: transparent;")
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)

        btn_collapse = QPushButton("◀", header_widget)
        btn_collapse.setFixedSize(22, 22)
        btn_collapse.setToolTip("Свернуть карточку в левую панель")
        btn_collapse.setStyleSheet(btn_style)
        header_layout.addWidget(btn_collapse)

        btn_menu = QPushButton("⋮", header_widget)
        btn_menu.setFixedSize(22, 22)
        btn_menu.setToolTip("Настройки отображения карточки")
        btn_menu.setStyleSheet(
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 14px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )
        header_layout.addWidget(btn_menu)

        btn_expand_hist = QPushButton("☐", header_widget)
        btn_expand_hist.setFixedSize(22, 22)
        btn_expand_hist.setToolTip("Развернуть историю карточки на всю ширину")
        btn_expand_hist.setStyleSheet(
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 13px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )
        btn_expand_hist.setVisible(False)
        header_layout.addWidget(btn_expand_hist)

        title_lbl = DraggableCardTitleLabel(title_text, header_widget)
        title_lbl.setStyleSheet("color: #1D6477; font-size: 12px; font-weight: bold;")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(title_lbl, stretch=1)

        frame_layout.addWidget(header_widget)

        line = QFrame(content_container)
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        line.setStyleSheet("color: #DDDDDD; margin-bottom: 2px;")
        frame_layout.addWidget(line)

        body_row = QWidget(content_container)
        body_row.setStyleSheet("border: none; background: transparent;")
        body_hbox = QHBoxLayout(body_row)
        body_hbox.setContentsMargins(0, 0, 0, 0)
        body_hbox.setSpacing(4)
        body_hbox.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        fixed_widget = QWidget(body_row)
        fixed_widget.setStyleSheet("border: none; background: transparent;")
        fixed_grid = QGridLayout(fixed_widget)
        fixed_grid.setContentsMargins(0, 0, 0, 0)
        fixed_grid.setSpacing(4)
        body_hbox.addWidget(fixed_widget, 0, Qt.AlignmentFlag.AlignTop)

        hist_scroll = QScrollArea(body_row)
        hist_scroll.setWidgetResizable(False)
        hist_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        hist_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        hist_scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:horizontal { height: 8px; background: #EAEAEA; border-radius: 3px; }
            QScrollBar::handle:horizontal { background: #B0C4CE; border-radius: 3px; min-width: 20px; }
            QScrollBar::handle:horizontal:hover { background: #1D6477; }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
        """)

        hist_widget = QWidget(hist_scroll)
        hist_widget.setStyleSheet("border: none; background: transparent;")
        hist_grid = QGridLayout(hist_widget)
        hist_grid.setContentsMargins(0, 0, 0, 0)
        hist_grid.setSpacing(4)
        hist_scroll.setWidget(hist_widget)

        body_hbox.addWidget(hist_scroll, 1, Qt.AlignmentFlag.AlignTop)
        frame_layout.addWidget(body_row)

        repeat_container = QWidget(content_container)
        repeat_container.setStyleSheet("border: none; background: transparent;")
        repeat_vbox = QVBoxLayout(repeat_container)
        repeat_vbox.setContentsMargins(0, 4, 0, 0)
        repeat_vbox.setSpacing(0)
        repeat_vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        repeat_container.setVisible(False)
        frame_layout.addWidget(repeat_container)

        outer_layout.addWidget(content_container, stretch=1)

        resize_grip = CardResizeGrip(frame)
        resize_grip.resized.connect(on_manual_resized)
        outer_layout.addWidget(resize_grip)

        collapsed_tab = QFrame(self.collapsed_dock)
        collapsed_tab.hide()
        collapsed_tab.setFixedWidth(self.COLLAPSED_CARD_WIDTH)
        collapsed_tab.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        collapsed_tab.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; background: transparent; color: #1D6477; font-size: 12px; font-weight: bold; }
        """)
        tab_layout = QVBoxLayout(collapsed_tab)
        tab_layout.setContentsMargins(3, 5, 3, 6)
        tab_layout.setSpacing(4)

        btn_expand = QPushButton("▶", collapsed_tab)
        btn_expand.setFixedSize(26, 22)
        btn_expand.setToolTip("Развернуть карточку")
        btn_expand.setStyleSheet(btn_style)
        tab_layout.addWidget(btn_expand, alignment=Qt.AlignmentFlag.AlignHCenter)

        vert_title_lbl = VerticalLabel(title_text, collapsed_tab)
        vert_title_lbl.setFixedWidth(26)
        vert_title_lbl.setToolTip("Нажмите, чтобы развернуть карточку")
        vert_title_lbl.clicked.connect(on_collapse_toggled)
        tab_layout.addWidget(vert_title_lbl, alignment=Qt.AlignmentFlag.AlignHCenter)

        collapsed_tab.setFixedHeight(collapsed_tab.sizeHint().height())

        ui_refs = {
            "collapsed_tab": collapsed_tab,
            "btn_expand_hist": btn_expand_hist,
            "resize_grip": resize_grip,
            "fixed_widget": fixed_widget,
            "fixed_grid": fixed_grid,
            "hist_grid": hist_grid,
            "hist_scroll": hist_scroll,
            "hist_widget": hist_widget,
            "repeat_container": repeat_container,
            "repeat_vbox": repeat_vbox
        }
        btn_collapse.clicked.connect(on_collapse_toggled)
        btn_expand.clicked.connect(on_collapse_toggled)
        btn_menu.clicked.connect(lambda checked=False: on_menu_requested(btn_menu))
        btn_expand_hist.clicked.connect(on_expand_history_toggled)

        return frame, title_lbl, ui_refs
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 3 ИЗ 10) ===
    def _open_card_settings_menu(self, view_name: str, card_idx: int, anchor_btn: QPushButton):
        cards_list = self.cards_registry.get(view_name, [])
        if not (0 <= card_idx < len(cards_list)):
            return
        card_ui = cards_list[card_idx]

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                border: 1px solid #999999;
                padding: 4px;
                font-size: 11px;
                color: #000000;
            }
            QMenu::item {
                padding: 5px 14px;
                border-radius: 2px;
                color: #000000;
            }
            QMenu::item:selected {
                background-color: #E6F2F7;
                color: #123E4A;
            }
            QMenu::separator {
                height: 1px;
                background: #DDDDDD;
                margin: 4px 4px;
            }
        """)

        fmt_widget = QWidget(menu)
        fmt_layout = QHBoxLayout(fmt_widget)
        fmt_layout.setContentsMargins(10, 4, 6, 4)
        fmt_layout.setSpacing(6)

        lbl_fmt = QLabel("Формат:", fmt_widget)
        lbl_fmt.setStyleSheet("color: #000000; font-size: 11px; font-weight: bold;")
        fmt_layout.addWidget(lbl_fmt)

        rb_dec = QRadioButton("Dec", fmt_widget)
        rb_hex = QRadioButton("Hex", fmt_widget)
        rb_bin = QRadioButton("Bin", fmt_widget)

        rb_style = """
            QRadioButton { color: #000000; font-size: 11px; font-weight: normal; background: transparent; }
            QRadioButton::indicator { width: 12px; height: 12px; border: 1px solid #777777; border-radius: 7px; background-color: #FFFFFF; }
            QRadioButton::indicator:checked { border: 2px solid #1D6477; background-color: #E6F2F7; width: 8px; height: 8px; padding: 2px; border-radius: 7px; }
        """
        for rb in (rb_dec, rb_hex, rb_bin):
            rb.setStyleSheet(rb_style)

        curr_fmt = card_ui.get("format", "dec")
        rb_dec.setChecked(curr_fmt == "dec")
        rb_hex.setChecked(curr_fmt == "hex")
        rb_bin.setChecked(curr_fmt == "bin")

        fmt_group = QButtonGroup(fmt_widget)
        fmt_group.addButton(rb_dec)
        fmt_group.addButton(rb_hex)
        fmt_group.addButton(rb_bin)

        rb_dec.toggled.connect(
            lambda ch: self._handle_card_format_toggle(view_name, card_idx, "dec") if ch else None)
        rb_hex.toggled.connect(
            lambda ch: self._handle_card_format_toggle(view_name, card_idx, "hex") if ch else None)
        rb_bin.toggled.connect(
            lambda ch: self._handle_card_format_toggle(view_name, card_idx, "bin") if ch else None)

        fmt_layout.addWidget(rb_dec)
        fmt_layout.addWidget(rb_hex)
        fmt_layout.addWidget(rb_bin)
        fmt_layout.addSpacing(8)

        btn_close_menu = QPushButton("✕", fmt_widget)
        btn_close_menu.setFixedSize(18, 18)
        btn_close_menu.setToolTip("Закрыть настройки")
        btn_close_menu.setStyleSheet(
            "QPushButton { border: 1px solid #CCCCCC; border-radius: 2px; background-color: #F5F5F5; "
            "color: #555555; font-weight: bold; font-size: 10px; padding: 0px; }"
            "QPushButton:hover { background-color: #FDECEA; border-color: #D9534F; color: #D9534F; }"
        )
        btn_close_menu.clicked.connect(menu.close)
        fmt_layout.addWidget(btn_close_menu)

        fmt_action = QWidgetAction(menu)
        fmt_action.setDefaultWidget(fmt_widget)
        menu.addAction(fmt_action)

        menu.addSeparator()

        hist_widget = QWidget(menu)
        hist_vbox = QVBoxLayout(hist_widget)
        hist_vbox.setContentsMargins(10, 4, 10, 4)
        hist_vbox.setSpacing(6)

        depth_row = QHBoxLayout()
        depth_row.setContentsMargins(0, 0, 0, 0)
        depth_row.setSpacing(2)

        lbl_d = QLabel("История:", hist_widget)
        lbl_d.setStyleSheet("color: #000000; font-size: 11px; font-weight: bold;")
        depth_row.addWidget(lbl_d)

        curr_d = [card_ui.get("history_depth", 1)]
        step_btn_style = (
            "QPushButton { border: 1px solid #999999; border-radius: 2px; background-color: #EAEAEA; "
            "color: #000000; font-weight: bold; font-size: 12px; padding: 0px; }"
            "QPushButton:hover { background-color: #D8E8EE; border-color: #1D6477; }"
        )

        btn_m = QPushButton("−", hist_widget)
        btn_m.setFixedSize(20, 20)
        btn_m.setStyleSheet(step_btn_style)

        lbl_d_val = QLabel(str(curr_d[0]), hist_widget)
        lbl_d_val.setFixedSize(24, 20)
        lbl_d_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_d_val.setStyleSheet(
            "border: 1px solid #999999; border-radius: 2px; background-color: #FFFFFF; "
            "color: #000000; font-family: monospace; font-size: 11px; font-weight: bold;"
        )

        btn_p = QPushButton("+", hist_widget)
        btn_p.setFixedSize(20, 20)
        btn_p.setStyleSheet(step_btn_style)

        def step_depth(delta: int):
            nv = max(1, min(20, curr_d[0] + delta))
            if nv != curr_d[0]:
                curr_d[0] = nv
                lbl_d_val.setText(str(nv))
                self._handle_card_depth_changed(view_name, card_idx, nv)

        btn_m.clicked.connect(lambda: step_depth(-1))
        btn_p.clicked.connect(lambda: step_depth(1))

        depth_row.addWidget(btn_m)
        depth_row.addWidget(lbl_d_val)
        depth_row.addWidget(btn_p)
        depth_row.addSpacing(8)

        btn_clear_hist = QPushButton("Очистить", hist_widget)
        btn_clear_hist.setFixedHeight(20)
        btn_clear_hist.setToolTip("Очистить накопленную историю значений этой карточки")
        btn_clear_hist.setStyleSheet(
            "QPushButton { border: 1px solid #D43F3A; border-radius: 2px; background-color: #FDECEA; "
            "color: #B52B27; font-size: 11px; font-weight: bold; padding: 0px 8px; }"
            "QPushButton:hover { background-color: #F9D6D3; }"
        )
        btn_clear_hist.clicked.connect(lambda: self._handle_card_clear_history(view_name, card_idx))
        depth_row.addWidget(btn_clear_hist)

        depth_row.addStretch()
        hist_vbox.addLayout(depth_row)

        if StructureViewMapper.is_sync_history_relevant(card_ui["meta"]):
            chk_sync = QCheckBox("Синхронно", hist_widget)
            chk_sync.setChecked(bool(card_ui.get("sync_history", False)))
            chk_sync.setStyleSheet("QCheckBox { color: #000000; font-size: 11px; font-weight: normal; spacing: 6px; }")
            chk_sync.toggled.connect(
                lambda checked: self._handle_card_sync_history_toggle(view_name, card_idx, checked)
            )
            hist_vbox.addWidget(chk_sync)

        hist_action = QWidgetAction(menu)
        hist_action.setDefaultWidget(hist_widget)
        menu.addAction(hist_action)

        menu.addSeparator()

        act_reset_w = menu.addAction("Автоширина столбцов")
        act_reset_w.triggered.connect(lambda: self._reset_card_manual_width(card_ui))

        pos = anchor_btn.mapToGlobal(anchor_btn.rect().bottomLeft())
        menu.exec(pos)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 4 ИЗ 10) ===
    @staticmethod
    def _clear_card_grids(card_ui: dict):
        ui = card_ui["ui_refs"]
        for grid in (ui["fixed_grid"], ui["hist_grid"]):
            while grid.count():
                item = grid.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.hide()
                    widget.deleteLater()

    @staticmethod
    def _max_line_advance(metrics: QFontMetrics, text: str) -> int:
        lines = str(text or "").splitlines()
        if not lines:
            return 0
        return max(metrics.horizontalAdvance(line) for line in lines)

    def _estimate_max_text_for_row(self, r_info: dict, fmt_type: str) -> str:
        f_type = r_info.get("type", "uint32_t")
        v_map = r_info.get("values_map", {})
        candidates = [StructureViewMapper.format_value(0, f_type, fmt_type, {})]
        if fmt_type == "dec" and isinstance(v_map, dict):
            for k, label_txt in v_map.items():
                candidates.append(f"{k} ({label_txt})")
        val_metrics = QFontMetrics(QFont("monospace", 9))
        return max(candidates, key=lambda s: self._max_line_advance(val_metrics, s))

    def _get_screen_available_width(self) -> int:
        """Возвращает доступную рабочую ширину текущего монитора."""
        screen = self.screen() or (self.parent().screen() if self.parent() else None)
        if screen is not None:
            return max(400, int(screen.availableGeometry().width()))
        return 1600

    def _get_window_chrome_overhead_width(self) -> int:
        """Считает точную суммарную ширину отступов окна, левой панели свернутых карточек и рамок."""
        has_collapsed = any(
            c.get("visible", True)
            and c.get("has_active_data", True)
            and c.get("collapsed", False)
            for c in self._ordered_cards
        )
        if has_collapsed:
            dock_hint_w = max(self.COLLAPSED_CARD_WIDTH, self.collapsed_dock.sizeHint().width())
            dock_w = dock_hint_w + 8
        else:
            dock_w = 0
        return 52 + dock_w

    def _reset_card_manual_width(self, card_ui: dict):
        card_ui["manual_card_width"] = None
        card_ui["history_expanded"] = False
        card_ui["max_seen_lbl_w"] = self.MIN_LABEL_WIDTH
        card_ui["max_seen_val_w"] = self.MIN_VAL_WIDTH
        self._recalculate_card_widths(card_ui)
        self._sync_window_width_on_history_change()

    def _handle_card_manual_resize(self, view_name: str, card_idx: int, delta_px: int):
        cards_list = self.cards_registry.get(view_name, [])
        if not (0 <= card_idx < len(cards_list)):
            return
        card_ui = cards_list[card_idx]
        if card_ui.get("collapsed", False):
            return

        curr_w = card_ui["frame"].width()
        min_allowed_w = max(
            180,
            card_ui.get("max_seen_lbl_w", self.MIN_LABEL_WIDTH)
            + card_ui.get("max_seen_val_w", self.MIN_VAL_WIDTH)
            + self.CARD_MARGINS_WIDTH + 10
        )
        new_w = max(min_allowed_w, curr_w + delta_px)
        card_ui["manual_card_width"] = new_w
        self._recalculate_card_widths(card_ui)
        self._sync_window_width_on_history_change()

    def _recalculate_card_widths(self, card_ui: dict, cap_to_viewport: bool = False) -> bool:
        frame = card_ui["frame"]
        ui = card_ui["ui_refs"]
        depth = max(1, int(card_ui.get("history_depth", 1)))
        hist_cols = max(0, depth - 1)
        is_hist_expanded = bool(card_ui.get("history_expanded", False))
        fmt_type = card_ui.get("format", "dec")
        sync_history = bool(card_ui.get("sync_history", False))
        lbl_widgets = card_ui.get("label_widgets", [])
        row_labels_map = card_ui.get("row_labels_map", {})
        inputs_map = card_ui.get("inputs", {})
        last_rows = card_ui.get("last_rows", [])
        repeat_widgets = card_ui.get("repeat_widgets", [])
        has_repeat = len(repeat_widgets) > 0

        btn_expand_hist = ui.get("btn_expand_hist")
        if btn_expand_hist is not None:
            can_expand = hist_cols > 1 and bool(last_rows)
            btn_expand_hist.setVisible(can_expand)
            if is_hist_expanded and can_expand:
                btn_expand_hist.setText("❐")
                btn_expand_hist.setToolTip("Вернуть компактную ширину истории карточки")
            else:
                btn_expand_hist.setText("☐")
                btn_expand_hist.setToolTip("Развернуть историю карточки на всю длину")

        lbl_metrics = QFontMetrics(QFont("Segoe UI", 9, QFont.Weight.Bold))
        val_metrics = QFontMetrics(QFont("monospace", 9))
        row_line_h = max(lbl_metrics.lineSpacing(), val_metrics.lineSpacing())

        max_lbl_w = max(self.MIN_LABEL_WIDTH, card_ui.get("max_seen_lbl_w", self.MIN_LABEL_WIDTH))
        if depth > 1:
            max_lbl_w = max(max_lbl_w, lbl_metrics.horizontalAdvance("Параметр") + 10)
        for lbl in lbl_widgets:
            max_lbl_w = max(max_lbl_w, self._max_line_advance(lbl_metrics, lbl.text()) + 14)
        card_ui["max_seen_lbl_w"] = max_lbl_w

        max_val_w = max(self.MIN_VAL_WIDTH, card_ui.get("max_seen_val_w", self.MIN_VAL_WIDTH))
        for col_idx in range(depth):
            if col_idx == 0:
                hdr_txt = "Тек."
            elif sync_history:
                hdr_txt = "0" if col_idx == 1 else f"-{col_idx - 1}"
            else:
                hdr_txt = f"-{col_idx}"
            max_val_w = max(max_val_w, lbl_metrics.horizontalAdvance(hdr_txt) + 12)
        for edits_list in inputs_map.values():
            for edit in edits_list:
                max_val_w = max(max_val_w, self._max_line_advance(val_metrics, edit.text()) + 14)
        for r_info in last_rows:
            worst_str = self._estimate_max_text_for_row(r_info, fmt_type)
            max_val_w = max(max_val_w, self._max_line_advance(val_metrics, worst_str) + 14)
        card_ui["max_seen_val_w"] = max_val_w

        for lbl in lbl_widgets:
            lbl.setFixedWidth(max_lbl_w)

        for r_info in last_rows:
            r_key = r_info["row_key"]
            lbl_w = row_labels_map.get(r_key)
            edits_list = inputs_map.get(r_key, [])
            num_lines = max(1, len((lbl_w.text() if lbl_w else "").splitlines()))
            for edit in edits_list:
                num_lines = max(num_lines, len(edit.text().splitlines()))
            target_row_h = 18 if num_lines == 1 else (num_lines * row_line_h + 4)
            if lbl_w is not None and lbl_w.height() != target_row_h:
                lbl_w.setFixedHeight(target_row_h)
            for edit in edits_list:
                if edit.height() != target_row_h:
                    edit.setFixedHeight(target_row_h)

        plain_title = f"{card_ui['base_label'].upper()} ● REC" if card_ui.get("is_logging") else card_ui["base_label"].upper()
        extra_btn_w = 26 if (btn_expand_hist is not None and btn_expand_hist.isVisible()) else 0
        title_min_w = lbl_metrics.horizontalAdvance(plain_title) + 76 + extra_btn_w

        fixed_part_w = max_lbl_w + self.GRID_SPACING + max_val_w
        hist_content_w = hist_cols * max_val_w + max(0, hist_cols - 1) * self.GRID_SPACING

        visible_hist_cols = hist_cols if is_hist_expanded else min(1, hist_cols)
        visible_hist_w = (
            visible_hist_cols * max_val_w + max(0, visible_hist_cols - 1) * self.GRID_SPACING
            if visible_hist_cols > 0 else 0
        )
        total_grid_w = fixed_part_w + (self.GRID_SPACING + visible_hist_w if visible_hist_cols > 0 else 0)
        auto_card_w = max(self.MIN_CARD_WIDTH, title_min_w, total_grid_w + self.CARD_MARGINS_WIDTH)

        manual_w = card_ui.get("manual_card_width")
        new_card_w = manual_w if manual_w is not None else auto_card_w

        if cap_to_viewport and manual_w is None and hist_cols > 0:
            max_screen_w = self._get_screen_available_width()
            overhead_w = self._get_window_chrome_overhead_width()
            max_viewport_card_w = max(
                self.MIN_CARD_WIDTH,
                fixed_part_w + self.CARD_MARGINS_WIDTH + 24,
                max_screen_w - overhead_w - 12
            )
            if new_card_w > max_viewport_card_w:
                new_card_w = max_viewport_card_w

        if hist_cols == 0 or not last_rows:
            ui["hist_scroll"].setVisible(False)
            if last_rows:
                curr_col_w = max(max_val_w, new_card_w - max_lbl_w - self.GRID_SPACING - self.CARD_MARGINS_WIDTH)
                for edits_list in inputs_map.values():
                    if edits_list:
                        edits_list[0].setFixedWidth(curr_col_w)
        else:
            avail_vals_w = max(0, new_card_w - max_lbl_w - self.GRID_SPACING - self.CARD_MARGINS_WIDTH)
            all_vals_auto_w = depth * max_val_w + (depth - 1) * self.GRID_SPACING

            if avail_vals_w >= all_vals_auto_w:
                col_w = int((avail_vals_w - (depth - 1) * self.GRID_SPACING) / depth)
                need_scrollbar = False
            else:
                col_w = max_val_w
                avail_hist_w = max(0, avail_vals_w - max_val_w - self.GRID_SPACING)
                need_scrollbar = avail_hist_w < hist_content_w

            for edits_list in inputs_map.values():
                for edit in edits_list:
                    edit.setFixedWidth(col_w)

            ui["fixed_widget"].adjustSize()
            exact_h = ui["fixed_widget"].sizeHint().height()
            exact_hist_w = hist_cols * col_w + max(0, hist_cols - 1) * self.GRID_SPACING

            ui["hist_widget"].setFixedSize(exact_hist_w, exact_h)
            ui["hist_scroll"].setFixedHeight(exact_h + (11 if need_scrollbar else 0))
            ui["hist_scroll"].setVisible(True)

        if has_repeat:
            inner_w = max(160, new_card_w - self.CARD_MARGINS_WIDTH + 6)
            for rw in repeat_widgets:
                rw["text_edit"].setFixedWidth(inner_w)
            ui["repeat_container"].setVisible(True)
        else:
            ui["repeat_container"].setVisible(False)

        if frame.minimumWidth() != new_card_w or frame.maximumWidth() != new_card_w:
            frame.setMinimumWidth(new_card_w)
            frame.setMaximumWidth(new_card_w)
            frame.updateGeometry()
            return True
        return False

    def _sync_window_width_on_history_change(self, changed_card_ui: dict = None):
        """
        Синхронизирует ширину главного окна при изменении истории или составе карточек:
        - Пока суммарная ширина карточек меньше ширины монитора — расширяет окно так, чтобы скролл не появлялся.
        - Если окно уперлось в ширину монитора — ограничивает его шириной монитора.
        """
        max_screen_w = self._get_screen_available_width()
        overhead_w = self._get_window_chrome_overhead_width()
        spacing = self.horizontal_layout.spacing()

        expanded_cards = [
            c for c in self._ordered_cards
            if c.get("visible", True)
            and c.get("has_active_data", True)
            and not c.get("collapsed", False)
        ]

        if not expanded_cards:
            if self.collapsed_dock.isVisible():
                dock_hint_w = max(self.COLLAPSED_CARD_WIDTH, self.collapsed_dock.sizeHint().width())
                target_w = min(max_screen_w, max(320, dock_hint_w + 56))
                self.resize(target_w, self.height())
            return

        if changed_card_ui is not None and changed_card_ui in expanded_cards:
            self._recalculate_card_widths(changed_card_ui, cap_to_viewport=True)

        total_cards_w = (
            sum(c["frame"].minimumWidth() for c in expanded_cards)
            + max(0, len(expanded_cards) - 1) * spacing
        )
        desired_win_w = total_cards_w + overhead_w
        final_win_w = min(desired_win_w, max_screen_w)

        if self.width() != final_win_w:
            self.resize(final_win_w, self.height())
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 5 ИЗ 10) ===
    def _populate_grid_rows(
            self,
            ui_refs: dict,
            rows_meta: list[dict],
            history_depth: int = 1,
            sync_history: bool = False,
            palette: dict = None
    ) -> tuple[dict[str, list[ValueCellLabel]], list[QLabel], dict[str, ParamDescriptionLabel]]:
        fixed_widget = ui_refs["fixed_widget"]
        hist_widget = ui_refs["hist_widget"]
        fixed_grid = ui_refs["fixed_grid"]
        hist_grid = ui_refs["hist_grid"]
        inputs_map = {}
        label_widgets = []
        row_labels_map = {}
        depth = max(1, int(history_depth))

        if not rows_meta:
            empty_lbl = QLabel("Ожидание данных...", parent=fixed_widget)
            empty_lbl.setStyleSheet("color: #777777; font-style: italic; font-weight: normal;")
            fixed_grid.addWidget(empty_lbl, 0, 0)
            empty_lbl.show()
            return inputs_map, label_widgets, row_labels_map

        row_offset = 0
        if depth > 1:
            hdr_param = QLabel("Параметр", parent=fixed_widget)
            hdr_param.setFixedHeight(16)
            hdr_param.setStyleSheet("color: #666666; font-size: 10px; font-weight: bold;")
            fixed_grid.addWidget(hdr_param, 0, 0)
            hdr_param.show()

            hdr_curr = QLabel("Тек.", parent=fixed_widget)
            hdr_curr.setFixedHeight(16)
            hdr_curr.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hdr_curr.setStyleSheet("color: #1D6477; font-size: 10px; font-weight: bold;")
            fixed_grid.addWidget(hdr_curr, 0, 1)
            hdr_curr.show()

            for col_idx in range(1, depth):
                if sync_history:
                    col_title = "0" if col_idx == 1 else f"-{col_idx - 1}"
                else:
                    col_title = f"-{col_idx}"

                hdr_col = QLabel(col_title, parent=hist_widget)
                hdr_col.setFixedHeight(16)
                hdr_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
                hdr_col.setStyleSheet("color: #777777; font-size: 10px; font-weight: normal;")
                hist_grid.addWidget(hdr_col, 0, col_idx - 1)
                hdr_col.show()
            row_offset = 1

        for idx, r_info in enumerate(rows_meta):
            grid_row = idx + row_offset
            row_key = r_info["row_key"]
            display_label = r_info["display_label"]
            description = r_info.get("description", "")
            is_bit = r_info.get("is_bit", False)

            lbl_name = ParamDescriptionLabel(display_label, description, is_bit=is_bit, parent=fixed_widget)
            lbl_name.setFixedHeight(18)
            lbl_name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            eff_color = StructureViewMapper.resolve_effective_row_color(r_info, r_info.get("value"), palette)
            lbl_name.apply_background_color(eff_color)

            fixed_grid.addWidget(lbl_name, grid_row, 0)
            lbl_name.show()
            label_widgets.append(lbl_name)
            row_labels_map[row_key] = lbl_name

            row_edits = []
            for col_idx in range(depth):
                cell_parent = fixed_widget if col_idx == 0 else hist_widget
                val_input = ValueCellLabel("—", is_current=(col_idx == 0), parent=cell_parent)
                val_input.setFixedHeight(18)
                if col_idx == 0:
                    fixed_grid.addWidget(val_input, grid_row, 1)
                else:
                    hist_grid.addWidget(val_input, grid_row, col_idx - 1)
                val_input.show()
                row_edits.append(val_input)

            inputs_map[row_key] = row_edits

        return inputs_map, label_widgets, row_labels_map
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 6 ИЗ 10) ===
    def _handle_repeat_text_resize(self, rw: dict, delta_y: int):
        """Ручное изменение высоты текстового поля мышью за нижнюю границу."""
        line_h = rw["line_h"]
        min_h = line_h + 6
        curr_h = rw["text_edit"].height()
        new_h = max(min_h, curr_h + delta_y)
        rw["manual_height"] = new_h
        self._update_repeat_widget_height(rw)

    def _update_repeat_widget_height(self, rw: dict):
        """
        Пересчитывает высоту текстового поля строго сверху вниз (с сохранением привязки карточки к TopBar):
        - если пользователь менял высоту вручную — сохраняет manual_height;
        - иначе всегда держит высоту по умолчанию равной max_lines (или 10 строк, если не задано);
        - нижний ползунок ручного растягивания доступен всегда.
        """
        te: QPlainTextEdit = rw["text_edit"]
        grip: RepeatTextResizeGrip = rw["resize_grip"]
        line_h = rw["line_h"]
        max_lines = rw["max_lines"]
        manual_h = rw["manual_height"]

        limit_lines = max_lines if max_lines is not None else 10

        has_h_scroll = te.horizontalScrollBar().maximum() > 0
        extra_h_scroll = 12 if has_h_scroll else 0
        one_line_h = line_h + 6 + extra_h_scroll

        if manual_h is not None:
            target_h = max(one_line_h, manual_h)
        else:
            target_h = limit_lines * line_h + 6 + extra_h_scroll

        if te.height() != target_h:
            te.setFixedHeight(target_h)
            te.updateGeometry()
            if te.parentWidget():
                te.parentWidget().updateGeometry()
            card_frame = rw.get("card_frame")
            if card_frame is not None:
                card_frame.updateGeometry()

        if not grip.isVisible():
            grip.setVisible(True)

    def _build_repeat_widgets(self, ui_refs: dict, card_meta: dict, card_frame: QFrame = None) -> list[dict]:
        """Создаёт многострочные текстовые поля высотой max_lines с постоянным ручным изменением высоты вниз."""
        parent_container = ui_refs["repeat_container"]
        repeat_vbox = ui_refs["repeat_vbox"]
        repeat_vbox.setSpacing(0)
        repeat_vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        repeat_widgets = []
        mono_font = QFont("Courier New", 9)
        line_h = QFontMetrics(mono_font).lineSpacing()

        for item in card_meta.get("items", []):
            if not isinstance(item, dict) or "repeat_block" not in item:
                continue
            block_id = str(item["repeat_block"]).strip()
            if not block_id:
                continue

            lbl_text = str(item.get("label") or "").strip()
            raw_max_lines = item.get("max_lines")
            max_lines = max(1, int(raw_max_lines)) if raw_max_lines is not None else None
            exclude_set = set(item.get("exclude", []))

            if lbl_text:
                lbl = QLabel(lbl_text, parent_container)
                lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
                lbl.setStyleSheet("color: #1D6477; font-size: 11px; font-weight: bold; margin-top: 2px; margin-bottom: 2px;")
                repeat_vbox.addWidget(lbl, 0, Qt.AlignmentFlag.AlignTop)

            te = QPlainTextEdit(parent_container)
            te.setReadOnly(True)
            te.setFont(mono_font)
            te.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            te.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            te.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            te.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            te.setPlaceholderText("Ожидание данных...")
            te.setStyleSheet("""
                QPlainTextEdit {
                    border: 1px solid #CCCCCC;
                    border-radius: 2px;
                    background-color: #FFFFFF;
                    color: #1A1A1A;
                    padding: 1px 3px;
                }
            """)
            repeat_vbox.addWidget(te, 0, Qt.AlignmentFlag.AlignTop)

            grip = RepeatTextResizeGrip(parent_container)
            grip.setVisible(True)
            repeat_vbox.addWidget(grip, 0, Qt.AlignmentFlag.AlignTop)

            rw_entry = {
                "block_id": block_id,
                "label": lbl_text,
                "max_lines": max_lines,
                "line_h": line_h,
                "manual_height": None,
                "exclude_set": exclude_set,
                "text_edit": te,
                "resize_grip": grip,
                "card_frame": card_frame,
                "last_frames": []
            }
            self._update_repeat_widget_height(rw_entry)
            grip.resized.connect(lambda dy, entry=rw_entry: self._handle_repeat_text_resize(entry, dy))
            repeat_widgets.append(rw_entry)

        return repeat_widgets
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 7 ИЗ 10) ===
    def _build_all_views(self, active_mappings: dict, view_definitions: dict):
        used_view_names = set(active_mappings.values())
        if not used_view_names:
            empty_lbl = QLabel("В текущей конфигурации отображения нет назначенных представлений View.", self.scroll_content_widget)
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
                show_mode = str(card_meta.get("show_mode", "always")).lower().strip()
                is_visible_cfg = bool(card_meta.get("visible", True))

                # Базовые значения из ViewStructures не содержат глубины истории — она хранится только в ui_state шаблона
                card_state_key = self._make_card_state_key(view_name, c_label)
                persisted_card_cfg = saved_cards_map.get(card_state_key, {})

                is_collapsed_cfg = bool(persisted_card_cfg.get("collapsed", card_meta.get("collapsed", False)))
                is_sync_cfg = bool(persisted_card_cfg.get("sync_history", card_meta.get("sync_history", False)))
                hist_depth = max(1, min(20, int(persisted_card_cfg.get("history_depth", 1))))
                fmt_cfg = str(persisted_card_cfg.get("format", "dec")).lower().strip()
                if fmt_cfg not in ("dec", "hex", "bin"):
                    fmt_cfg = "dec"
                is_hist_expanded_cfg = bool(persisted_card_cfg.get("history_expanded", False)) and hist_depth > 2
                manual_width_cfg = persisted_card_cfg.get("manual_card_width")
                if manual_width_cfg is not None:
                    try:
                        manual_width_cfg = max(180, int(manual_width_cfg))
                    except (TypeError, ValueError):
                        manual_width_cfg = None

                frame, title_lbl, ui_refs = self._create_card_frame(
                    c_label.upper(),
                    lambda checked=False, v=view_name, idx=card_idx: self._handle_card_collapse_toggle(v, idx),
                    lambda btn, v=view_name, idx=card_idx: self._open_card_settings_menu(v, idx, btn),
                    lambda checked=False, v=view_name, idx=card_idx: self._handle_card_history_expand_toggle(v, idx),
                    lambda d_px, v=view_name, idx=card_idx: self._handle_card_manual_resize(v, idx, d_px)
                )

                initial_rows = StructureViewMapper.build_initial_card_rows(
                    card_meta, self.all_structures, target_struct_name
                )
                inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                    ui_refs, initial_rows, hist_depth, is_sync_cfg, palette=combined_palette
                )
                repeat_widgets = self._build_repeat_widgets(ui_refs, card_meta, card_frame=frame)

                saved_repeat_heights = persisted_card_cfg.get("repeat_heights", {})
                if isinstance(saved_repeat_heights, dict):
                    for rw in repeat_widgets:
                        h_val = saved_repeat_heights.get(rw["block_id"])
                        if h_val is not None:
                            try:
                                rw["manual_height"] = int(h_val)
                                self._update_repeat_widget_height(rw)
                            except (TypeError, ValueError):
                                pass

                is_initially_active = is_visible_cfg and (show_mode != "on_data")

                card_entry = {
                    "view_name": view_name,
                    "card_idx": card_idx,
                    "meta": card_meta,
                    "base_label": c_label,
                    "show_mode": show_mode,
                    "visible": is_visible_cfg,
                    "has_active_data": is_initially_active,
                    "collapsed": is_collapsed_cfg,
                    "history_expanded": is_hist_expanded_cfg,
                    "sync_history": is_sync_cfg,
                    "ui_refs": ui_refs,
                    "history_depth": hist_depth,
                    "frame": frame,
                    "title_lbl": title_lbl,
                    "inputs": inputs_map,
                    "label_widgets": label_widgets,
                    "row_labels_map": row_labels_map,
                    "repeat_widgets": repeat_widgets,
                    "colors_palette": combined_palette,
                    "format": fmt_cfg,
                    "last_rows": initial_rows,
                    "max_seen_lbl_w": self.MIN_LABEL_WIDTH,
                    "max_seen_val_w": self.MIN_VAL_WIDTH,
                    "manual_card_width": manual_width_cfg
                }
                title_lbl.drag_started.connect(lambda gx, c=card_entry: self._on_card_drag_start(c, gx))
                title_lbl.drag_moved.connect(lambda gx, c=card_entry: self._on_card_drag_move(c, gx))
                title_lbl.drag_finished.connect(lambda c=card_entry: self._on_card_drag_end(c))

                self._recalculate_card_widths(card_entry, cap_to_viewport=True)
                self.cards_registry[view_name].append(card_entry)
                self._ordered_cards.append(card_entry)
                self.horizontal_layout.addWidget(frame, 0, Qt.AlignmentFlag.AlignTop)

        if saved_order:
            order_index = {key: idx for idx, key in enumerate(saved_order)}
            fallback_base = len(saved_order)
            self._ordered_cards.sort(
                key=lambda c: order_index.get(
                    self._make_card_state_key(c["view_name"], c["base_label"]),
                    fallback_base
                )
            )

        self.topbar_layout.addStretch()
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 8 ИЗ 10) ===
    def _on_card_drag_start(self, card_ui: dict, global_x: int):
        """Визуально выделяет перетаскиваемую карточку при зажатии заголовка."""
        card_ui["frame"].setStyleSheet("""
            QFrame { border: 2px solid #1D6477; border-radius: 4px; background-color: #F0F7FA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
        """)

    def _on_card_drag_move(self, card_ui: dict, global_x: int):
        """Меняет карточку местами с соседними развёрнутыми карточками при пересечении их центра."""
        if card_ui not in self._ordered_cards:
            return

        visible_expanded = [
            c for c in self._ordered_cards
            if c.get("visible", True)
            and c.get("has_active_data", True)
            and not c.get("collapsed", False)
        ]
        if len(visible_expanded) < 2 or card_ui not in visible_expanded:
            return

        vis_idx = visible_expanded.index(card_ui)
        swapped = False

        if vis_idx > 0:
            left_card = visible_expanded[vis_idx - 1]
            left_frame = left_card["frame"]
            left_center_x = left_frame.mapToGlobal(left_frame.rect().center()).x()
            if global_x < left_center_x:
                i1 = self._ordered_cards.index(card_ui)
                i2 = self._ordered_cards.index(left_card)
                self._ordered_cards[i1], self._ordered_cards[i2] = self._ordered_cards[i2], self._ordered_cards[i1]
                swapped = True

        if not swapped and vis_idx < len(visible_expanded) - 1:
            right_card = visible_expanded[vis_idx + 1]
            right_frame = right_card["frame"]
            right_center_x = right_frame.mapToGlobal(right_frame.rect().center()).x()
            if global_x > right_center_x:
                i1 = self._ordered_cards.index(card_ui)
                i2 = self._ordered_cards.index(right_card)
                self._ordered_cards[i1], self._ordered_cards[i2] = self._ordered_cards[i2], self._ordered_cards[i1]
                swapped = True

        if swapped:
            self._relayout_cards()

    def _on_card_drag_end(self, card_ui: dict):
        """Возвращает стандартную рамку карточки после завершения перетаскивания."""
        card_ui["frame"].setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
        """)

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

        for card_ui in self._ordered_cards:
            frame = card_ui["frame"]
            tab = card_ui["ui_refs"]["collapsed_tab"]
            is_active = card_ui.get("visible", True) and card_ui.get("has_active_data", True)

            if not is_active:
                frame.setVisible(False)
                tab.setVisible(False)
                continue

            if card_ui.get("collapsed", False):
                frame.setVisible(False)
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
                self.horizontal_layout.addWidget(frame, 0, Qt.AlignmentFlag.AlignTop)
                frame.setVisible(True)

        self.horizontal_layout.addStretch()
        self.collapsed_dock.setVisible(has_collapsed)

    def _adjust_window_size(self):
        expanded_widths = []
        for card_ui in self._ordered_cards:
            if card_ui.get("visible", True) and card_ui.get("has_active_data", True):
                if not card_ui.get("collapsed", False):
                    expanded_widths.append(card_ui["frame"].minimumWidth())

        max_screen_width = self._get_screen_available_width()
        overhead_w = self._get_window_chrome_overhead_width()

        if not expanded_widths:
            if self.collapsed_dock.isVisible():
                dock_hint_w = max(self.COLLAPSED_CARD_WIDTH, self.collapsed_dock.sizeHint().width())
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

    def _handle_card_collapse_toggle(self, view_name: str, card_idx: int):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["collapsed"] = not card_ui.get("collapsed", False)
            self._relayout_cards()
            self._sync_window_width_on_history_change()

    def _handle_card_history_expand_toggle(self, view_name: str, card_idx: int):
        """Разворачивает или сворачивает историю карточки на всю ширину."""
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            if card_ui.get("collapsed", False):
                return
            card_ui["history_expanded"] = not card_ui.get("history_expanded", False)
            card_ui["manual_card_width"] = None
            self._recalculate_card_widths(card_ui, cap_to_viewport=True)
            self._sync_window_width_on_history_change(card_ui)

    def _handle_card_sync_history_toggle(self, view_name: str, card_idx: int, sync_enabled: bool):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["sync_history"] = sync_enabled
            depth = card_ui.get("history_depth", 1)

            self._clear_card_grids(card_ui)
            inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                card_ui["ui_refs"],
                card_ui["last_rows"],
                depth,
                sync_enabled,
                palette=card_ui.get("colors_palette")
            )
            card_ui["inputs"] = inputs_map
            card_ui["label_widgets"] = label_widgets
            card_ui["row_labels_map"] = row_labels_map

            self._render_card_values(view_name, card_ui)

    def _handle_card_format_toggle(self, view_name: str, card_idx: int, fmt_type: str):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            cards_list[card_idx]["format"] = fmt_type
            cards_list[card_idx]["max_seen_val_w"] = self.MIN_VAL_WIDTH
            self._render_card_values(view_name, cards_list[card_idx])

    def _handle_card_depth_changed(self, view_name: str, card_idx: int, new_depth: int):
        cards_list = self.cards_registry.get(view_name, [])
        if 0 <= card_idx < len(cards_list):
            card_ui = cards_list[card_idx]
            card_ui["history_depth"] = new_depth
            if new_depth <= 2:
                card_ui["history_expanded"] = False
            sync_enabled = bool(card_ui.get("sync_history", False))

            if self.history_model and new_depth > self.history_model.max_depth:
                self.history_model.set_max_depth(new_depth)

            self._clear_card_grids(card_ui)
            inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                card_ui["ui_refs"],
                card_ui["last_rows"],
                new_depth,
                sync_enabled,
                palette=card_ui.get("colors_palette")
            )
            card_ui["inputs"] = inputs_map
            card_ui["label_widgets"] = label_widgets
            card_ui["row_labels_map"] = row_labels_map

            self._render_card_values(view_name, card_ui)
            self._sync_window_width_on_history_change(card_ui)

    def _handle_card_clear_history(self, view_name: str, card_idx: int):
        """Очищает историю выбранной карточки, сохраняя заданную пользователем высоту текстовых полей."""
        cards_list = self.cards_registry.get(view_name, [])
        if not (0 <= card_idx < len(cards_list)):
            return
        card_ui = cards_list[card_idx]

        if self.history_model:
            self.history_model.clear_card(view_name, card_idx)

        for rw in card_ui.get("repeat_widgets", []):
            rw["last_frames"] = []
            rw["text_edit"].clear()
            self._update_repeat_widget_height(rw)

        view_meta = self.view_definitions.get(view_name, {})
        target_struct_name = view_meta.get("target_structure") or view_name
        reset_rows = StructureViewMapper.build_initial_card_rows(
            card_ui["meta"], self.all_structures, target_struct_name
        )

        depth = card_ui.get("history_depth", 1)
        sync_enabled = bool(card_ui.get("sync_history", False))

        self._clear_card_grids(card_ui)
        inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
            card_ui["ui_refs"],
            reset_rows,
            depth,
            sync_enabled,
            palette=card_ui.get("colors_palette")
        )
        card_ui["inputs"] = inputs_map
        card_ui["label_widgets"] = label_widgets
        card_ui["row_labels_map"] = row_labels_map
        card_ui["last_rows"] = reset_rows

        self._render_card_values(view_name, card_ui)
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 9 ИЗ 10) ===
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

    def _render_card_values(self, view_name: str, card_ui: dict) -> bool:
        fmt_type = card_ui.get("format", "dec")
        depth = card_ui.get("history_depth", 1)
        inputs = card_ui.get("inputs", {})
        row_labels_map = card_ui.get("row_labels_map", {})
        palette = card_ui.get("colors_palette")
        card_meta = card_ui["meta"]
        is_accumulating = StructureViewMapper.is_sync_history_relevant(card_meta)
        sync_history = bool(card_ui.get("sync_history", False))
        card_idx = card_ui.get("card_idx", 0)
        last_rows = card_ui.get("last_rows", [])
        branch_key = StructureViewMapper.get_card_branch_key(card_meta, last_rows)

        for r_info in last_rows:
            r_key = r_info["row_key"]
            p_name = r_info.get("param_name", "")
            edits_list = inputs.get(r_key, [])
            if not edits_list:
                continue

            hist_values = []
            if self.history_model and p_name:
                if is_accumulating:
                    hist_values = self.history_model.get_persistent_history(
                        view_name, card_idx, p_name, depth, sync_history=sync_history
                    )
                else:
                    hist_values = self.history_model.get_dynamic_history(
                        view_name, card_idx, p_name, depth, branch_key=branch_key
                    )
            elif r_info.get("value") is not None:
                hist_values = [r_info["value"]]

            current_val = hist_values[0] if hist_values else r_info.get("value")
            lbl_widget = row_labels_map.get(r_key)
            if lbl_widget is not None:
                lbl_widget._base_text = r_info["display_label"]
                lbl_widget.set_description(r_info.get("description", ""))
                eff_color = StructureViewMapper.resolve_effective_row_color(r_info, current_val, palette)
                lbl_widget.apply_background_color(eff_color)

            for col_idx, edit_widget in enumerate(edits_list):
                if col_idx < len(hist_values) and hist_values[col_idx] is not None:
                    formatted = StructureViewMapper.format_value(
                        hist_values[col_idx],
                        r_info["type"],
                        fmt_type,
                        r_info.get("values_map", {})
                    )
                    edit_widget.setText(formatted)
                else:
                    edit_widget.setText("—")

        res = self._recalculate_card_widths(card_ui)

        for rw in card_ui.get("repeat_widgets", []):
            b_id = rw["block_id"]
            frames = (
                self.history_model.get_repeat_history(view_name, card_idx, b_id, depth)
                if self.history_model else rw.get("last_frames", [])
            )
            rw["last_frames"] = frames
            txt = StructureViewMapper.format_repeat_history_text(frames, fmt_type, rw["exclude_set"])
            if rw["text_edit"].toPlainText() != txt:
                rw["text_edit"].setPlainText(txt)
            self._update_repeat_widget_height(rw)

        return res
    # === ФАЙЛ: app/views/StructuresDisplayView.py (ЧАСТЬ 10 ИЗ 10 — КОНЕЦ ФАЙЛА) ===
    def _record_card_telemetry_log_line(self, card_ui: dict, effective_rows: list[dict]):
        """Записывает строку времени и значений карточки в открытый текстовый лог."""
        if not card_ui.get("is_logging") or not card_ui.get("log_file_path"):
            return

        log_path = card_ui["log_file_path"]
        fmt_type = card_ui.get("format", "dec")
        current_headers = [
            " ".join(str(r.get("display_label") or r.get("param_name", "")).splitlines()).strip()
            for r in effective_rows
        ]

        if not card_ui.get("log_headers"):
            if not self.card_log_manager.write_card_log_header(log_path, current_headers):
                return
            card_ui["log_headers"] = list(current_headers)

        row_by_header = {}
        for r_info in effective_rows:
            hdr = " ".join(str(r_info.get("display_label") or r_info.get("param_name", "")).splitlines()).strip()
            val = r_info.get("value")
            if val is not None:
                raw_formatted = StructureViewMapper.format_value(
                    val, r_info["type"], fmt_type, r_info.get("values_map", {})
                )
                row_by_header[hdr] = " ".join(str(raw_formatted).splitlines()).strip()
            else:
                row_by_header[hdr] = "—"

        ordered_values = [row_by_header.get(h, "—") for h in card_ui["log_headers"]]
        ts_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.card_log_manager.append_card_log_row(log_path, ts_str, ordered_values)

    @pyqtSlot(str, dict)
    def update_view_data(self, view_name: str, unpacked_data: dict):
        items_dict = unpacked_data.get("items", {})
        unpacked_palette = unpacked_data.get("colors")

        if view_name in self.topbar_registry:
            for src_key, entry in self.topbar_registry[view_name].items():
                if src_key in items_dict:
                    entry["info"] = items_dict[src_key]
            self._refresh_topbar(view_name)

        cards_list = self.cards_registry.get(view_name, [])

        for card_ui in cards_list:
            if not card_ui.get("visible", True):
                continue

            if isinstance(unpacked_palette, dict) and unpacked_palette:
                merged_palette = dict(unpacked_palette)
                merged_palette.update(card_ui.get("colors_palette") or {})
                card_ui["colors_palette"] = merged_palette

            card_meta = card_ui["meta"]
            show_mode = card_ui["show_mode"]
            is_persistent = bool(card_meta.get("persistent", False))
            is_accumulating = StructureViewMapper.is_sync_history_relevant(card_meta)
            depth = card_ui.get("history_depth", 1)
            card_idx = card_ui.get("card_idx", 0)

            new_rows = StructureViewMapper.resolve_card_rows_from_data(card_meta, unpacked_data)
            repeat_entries = StructureViewMapper.resolve_card_repeat_entries(card_meta, unpacked_data)
            has_data = len(new_rows) > 0 or len(repeat_entries) > 0

            if show_mode == "on_data" and not is_persistent:
                if card_ui.get("has_active_data") != has_data:
                    card_ui["has_active_data"] = has_data
                    self._relayout_cards()
                if not has_data:
                    continue

            if not has_data:
                continue

            if new_rows:
                if is_accumulating:
                    merged_rows = list(card_ui["last_rows"])
                    existing_map = {r["row_key"]: r for r in merged_rows}
                    for r in new_rows:
                        rk = r["row_key"]
                        if rk in existing_map:
                            existing_map[rk].update(r)
                        else:
                            merged_rows.append(r)
                            existing_map[rk] = r
                    effective_rows = merged_rows

                    if self.history_model:
                        all_card_params = [r["param_name"] for r in effective_rows]
                        present_values = {r["param_name"]: r["value"] for r in new_rows}
                        self.history_model.record_persistent_step(view_name, card_idx, all_card_params, present_values)
                else:
                    effective_rows = new_rows
                    if self.history_model:
                        branch_key = StructureViewMapper.get_card_branch_key(card_meta, new_rows)
                        values_by_param = {r["param_name"]: r["value"] for r in new_rows}
                        self.history_model.record_dynamic_frame(view_name, card_idx, values_by_param, branch_key=branch_key)

                old_keys = [r["row_key"] for r in card_ui["last_rows"]]
                new_keys = [r["row_key"] for r in effective_rows]

                if old_keys != new_keys:
                    sync_enabled = bool(card_ui.get("sync_history", False))
                    self._clear_card_grids(card_ui)
                    inputs_map, label_widgets, row_labels_map = self._populate_grid_rows(
                        card_ui["ui_refs"],
                        effective_rows,
                        depth,
                        sync_enabled,
                        palette=card_ui.get("colors_palette")
                    )
                    card_ui["inputs"] = inputs_map
                    card_ui["label_widgets"] = label_widgets
                    card_ui["row_labels_map"] = row_labels_map

                card_ui["last_rows"] = effective_rows
            else:
                effective_rows = card_ui["last_rows"]

            if repeat_entries:
                ts_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
                for rep in repeat_entries:
                    frame_entry = {
                        "timestamp": ts_str,
                        "records": rep["records"],
                        "trailing_bytes": rep["trailing_bytes"]
                    }
                    if self.history_model:
                        self.history_model.record_repeat_frame(view_name, card_idx, rep["block_id"], frame_entry)
                    else:
                        for rw in card_ui.get("repeat_widgets", []):
                            if rw["block_id"] == rep["block_id"]:
                                rw["last_frames"] = ([frame_entry] + rw.get("last_frames", []))[:depth]

            self._render_card_values(view_name, card_ui)
            if effective_rows:
                self._record_card_telemetry_log_line(card_ui, effective_rows)
