# === ФАЙЛ: app/views/structures_display/StructureCardWidget.py (ЧАСТЬ 1 ИЗ 5) ===
import datetime
from typing import Callable, Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QMenu, QWidgetAction,
    QCheckBox, QLabel, QPlainTextEdit, QScrollArea, QFrame, QPushButton,
    QRadioButton, QButtonGroup, QSizePolicy
)
from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtCore import Qt, pyqtSignal
from app.models.StructureViewMapper import StructureViewMapper
from app.views.structures_display.widgets import (
    DraggableCardTitleLabel,
    ValueCellLabel,
    VerticalLabel,
    CardResizeGrip,
    RepeatTextResizeGrip,
    ParamDescriptionLabel,
)


class StructureCardWidget(QFrame):
    """
    Виджет одной карточки отображения структуры данных.
    Инкапсулирует состояние карточки, сетку параметров, историю, repeat-блоки,
    вкладку свёрнутого состояния и запись построчного лога.
    """

    collapse_toggled = pyqtSignal(object)
    history_expand_toggled = pyqtSignal(object)
    depth_changed = pyqtSignal(object)
    manual_resized = pyqtSignal(object)
    width_reset_requested = pyqtSignal(object)
    visibility_changed = pyqtSignal(object)
    drag_started = pyqtSignal(object, int)
    drag_moved = pyqtSignal(object, int)
    drag_finished = pyqtSignal(object)

    MIN_CARD_WIDTH = 220
    COLLAPSED_CARD_WIDTH = 34
    MIN_LABEL_WIDTH = 85
    MIN_VAL_WIDTH = 60
    CARD_MARGINS_WIDTH = 22
    GRID_SPACING = 4

    def __init__(
        self,
        view_name: str,
        card_idx: int,
        card_meta: dict,
        target_struct_name: str,
        all_structures: dict,
        combined_palette: dict,
        persisted_cfg: dict,
        collapsed_dock_parent: QWidget,
        get_max_card_viewport_width_fn: Callable[[int, int], int],
        parent=None
    ):
        super().__init__(parent)
        self.view_name = view_name
        self.card_idx = card_idx
        self.meta = card_meta
        self.target_struct_name = target_struct_name
        self.all_structures = all_structures
        self.colors_palette = dict(combined_palette)
        self._get_max_card_viewport_width = get_max_card_viewport_width_fn

        self.base_label = str(card_meta.get("label", f"Карточка #{card_idx + 1}")).strip()
        self.show_mode = str(card_meta.get("show_mode", "always")).lower().strip()
        self.is_visible_cfg = bool(card_meta.get("visible", True))
        self.has_active_data = self.is_visible_cfg and (self.show_mode != "on_data")

        self.collapsed = bool(persisted_cfg.get("collapsed", card_meta.get("collapsed", False)))
        self.sync_history = bool(persisted_cfg.get("sync_history", card_meta.get("sync_history", False)))
        self.history_depth = max(1, min(20, int(persisted_cfg.get("history_depth", 1))))

        fmt_cfg = str(persisted_cfg.get("format", "dec")).lower().strip()
        self.format = fmt_cfg if fmt_cfg in ("dec", "hex", "bin") else "dec"

        self.history_expanded = bool(persisted_cfg.get("history_expanded", False)) and self.history_depth > 2
        manual_w = persisted_cfg.get("manual_card_width")
        if manual_w is not None:
            try:
                self.manual_card_width: Optional[int] = max(180, int(manual_w))
            except (TypeError, ValueError):
                self.manual_card_width = None
        else:
            self.manual_card_width = None

        self.max_seen_lbl_w = self.MIN_LABEL_WIDTH
        self.max_seen_val_w = self.MIN_VAL_WIDTH
        self.history_model = None

        self.is_logging = False
        self.log_file_path = None
        self.log_headers: list[str] = []

        self.inputs: dict[str, list[ValueCellLabel]] = {}
        self.label_widgets: list[ParamDescriptionLabel] = []
        self.row_labels_map: dict[str, ParamDescriptionLabel] = {}
        self.repeat_widgets: list[dict] = []

        self._init_ui(collapsed_dock_parent)

        self.last_rows = StructureViewMapper.build_initial_card_rows(
            self.meta, self.all_structures, self.target_struct_name
        )
        self.inputs, self.label_widgets, self.row_labels_map = self._populate_grid_rows(
            self.last_rows, self.history_depth, self.sync_history
        )
        self.repeat_widgets = self._build_repeat_widgets()

        saved_repeat_heights = persisted_cfg.get("repeat_heights", {})
        if isinstance(saved_repeat_heights, dict):
            for rw in self.repeat_widgets:
                h_val = saved_repeat_heights.get(rw["block_id"])
                if h_val is not None:
                    try:
                        rw["manual_height"] = int(h_val)
                        self._update_repeat_widget_height(rw)
                    except (TypeError, ValueError):
                        pass

        self.recalculate_widths(cap_to_viewport=True)

    @property
    def state_key(self) -> str:
        return f"{self.view_name}::{self.base_label}"

    @property
    def is_effectively_active(self) -> bool:
        return self.is_visible_cfg and self.has_active_data

    def set_history_model(self, history_model):
        self.history_model = history_model

    def export_ui_state(self) -> dict:
        repeat_heights = {}
        for rw in self.repeat_widgets:
            if rw.get("manual_height") is not None:
                repeat_heights[rw["block_id"]] = int(rw["manual_height"])

        entry = {
            "collapsed": bool(self.collapsed),
            "history_depth": max(1, min(20, int(self.history_depth))),
            "sync_history": bool(self.sync_history),
            "format": str(self.format),
            "history_expanded": bool(self.history_expanded),
        }
        if self.manual_card_width is not None:
            entry["manual_card_width"] = int(self.manual_card_width)
        if repeat_heights:
            entry["repeat_heights"] = repeat_heights
        return entry
    # === ФАЙЛ: app/views/structures_display/StructureCardWidget.py (ЧАСТЬ 2 ИЗ 5) ===
    def _init_ui(self, collapsed_dock_parent: QWidget):
        btn_style = (
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 11px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )

        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._apply_normal_border_style()

        outer_layout = QHBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        content_container = QWidget(self)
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

        self.btn_expand_hist = QPushButton("☐", header_widget)
        self.btn_expand_hist.setFixedSize(22, 22)
        self.btn_expand_hist.setToolTip("Развернуть историю карточки на всю ширину")
        self.btn_expand_hist.setStyleSheet(
            "QPushButton { border: 1px solid #B0C4CE; border-radius: 2px; background-color: #E6F2F7; "
            "color: #1D6477; font-weight: bold; font-size: 13px; padding: 0px; }"
            "QPushButton:hover { background-color: #D0E6EE; border-color: #1D6477; }"
        )
        self.btn_expand_hist.setVisible(False)
        header_layout.addWidget(self.btn_expand_hist)

        self.title_lbl = DraggableCardTitleLabel(self.base_label.upper(), header_widget)
        self.title_lbl.setStyleSheet("color: #1D6477; font-size: 12px; font-weight: bold;")
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(self.title_lbl, stretch=1)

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

        self.fixed_widget = QWidget(body_row)
        self.fixed_widget.setStyleSheet("border: none; background: transparent;")
        self.fixed_grid = QGridLayout(self.fixed_widget)
        self.fixed_grid.setContentsMargins(0, 0, 0, 0)
        self.fixed_grid.setSpacing(4)
        body_hbox.addWidget(self.fixed_widget, 0, Qt.AlignmentFlag.AlignTop)

        self.hist_scroll = QScrollArea(body_row)
        self.hist_scroll.setWidgetResizable(False)
        self.hist_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.hist_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.hist_scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:horizontal { height: 8px; background: #EAEAEA; border-radius: 3px; }
            QScrollBar::handle:horizontal { background: #B0C4CE; border-radius: 3px; min-width: 20px; }
            QScrollBar::handle:horizontal:hover { background: #1D6477; }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
        """)

        self.hist_widget = QWidget(self.hist_scroll)
        self.hist_widget.setStyleSheet("border: none; background: transparent;")
        self.hist_grid = QGridLayout(self.hist_widget)
        self.hist_grid.setContentsMargins(0, 0, 0, 0)
        self.hist_grid.setSpacing(4)
        self.hist_scroll.setWidget(self.hist_widget)

        body_hbox.addWidget(self.hist_scroll, 1, Qt.AlignmentFlag.AlignTop)
        frame_layout.addWidget(body_row)

        self.repeat_container = QWidget(content_container)
        self.repeat_container.setStyleSheet("border: none; background: transparent;")
        self.repeat_vbox = QVBoxLayout(self.repeat_container)
        self.repeat_vbox.setContentsMargins(0, 4, 0, 0)
        self.repeat_vbox.setSpacing(0)
        self.repeat_vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.repeat_container.setVisible(False)
        frame_layout.addWidget(self.repeat_container)

        outer_layout.addWidget(content_container, stretch=1)

        self.resize_grip = CardResizeGrip(self)
        self.resize_grip.resized.connect(self._on_manual_resize)
        outer_layout.addWidget(self.resize_grip)

        self.collapsed_tab = QFrame(collapsed_dock_parent)
        self.collapsed_tab.hide()
        self.collapsed_tab.setFixedWidth(self.COLLAPSED_CARD_WIDTH)
        self.collapsed_tab.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.collapsed_tab.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; background: transparent; color: #1D6477; font-size: 12px; font-weight: bold; }
        """)
        tab_layout = QVBoxLayout(self.collapsed_tab)
        tab_layout.setContentsMargins(3, 5, 3, 6)
        tab_layout.setSpacing(4)

        btn_expand = QPushButton("▶", self.collapsed_tab)
        btn_expand.setFixedSize(26, 22)
        btn_expand.setToolTip("Развернуть карточку")
        btn_expand.setStyleSheet(btn_style)
        tab_layout.addWidget(btn_expand, alignment=Qt.AlignmentFlag.AlignHCenter)

        vert_title_lbl = VerticalLabel(self.base_label.upper(), self.collapsed_tab)
        vert_title_lbl.setFixedWidth(26)
        vert_title_lbl.setToolTip("Нажмите, чтобы развернуть карточку")
        vert_title_lbl.clicked.connect(self._toggle_collapse)
        tab_layout.addWidget(vert_title_lbl, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.collapsed_tab.setFixedHeight(self.collapsed_tab.sizeHint().height())

        btn_collapse.clicked.connect(self._toggle_collapse)
        btn_expand.clicked.connect(self._toggle_collapse)
        btn_menu.clicked.connect(lambda checked=False: self._open_settings_menu(btn_menu))
        self.btn_expand_hist.clicked.connect(self._toggle_history_expand)

        self.title_lbl.drag_started.connect(self._on_drag_start)
        self.title_lbl.drag_moved.connect(lambda gx: self.drag_moved.emit(self, gx))
        self.title_lbl.drag_finished.connect(self._on_drag_end)

    def _apply_normal_border_style(self):
        self.setStyleSheet("""
            QFrame { border: 1px solid #999999; border-radius: 4px; background-color: #FAFAFA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
        """)

    def _on_drag_start(self, global_x: int):
        self.setStyleSheet("""
            QFrame { border: 2px solid #1D6477; border-radius: 4px; background-color: #F0F7FA; }
            QLabel { border: none; font-weight: bold; color: #444444; font-size: 11px; }
            QLineEdit {
                border: 1px solid #CCCCCC; border-radius: 1px; background-color: #FFFFFF;
                color: #0000FF; font-family: monospace; font-size: 11px; height: 18px; padding-left: 2px;
            }
        """)
        self.drag_started.emit(self, global_x)

    def _on_drag_end(self):
        self._apply_normal_border_style()
        self.drag_finished.emit(self)

    def _toggle_collapse(self):
        self.collapsed = not self.collapsed
        self.collapse_toggled.emit(self)

    def _toggle_history_expand(self):
        if self.collapsed:
            return
        self.history_expanded = not self.history_expanded
        self.manual_card_width = None
        self.recalculate_widths(cap_to_viewport=True)
        self.history_expand_toggled.emit(self)
    # === ФАЙЛ: app/views/structures_display/StructureCardWidget.py (ЧАСТЬ 3 ИЗ 5) ===
    def _open_settings_menu(self, anchor_btn: QPushButton):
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

        rb_dec.setChecked(self.format == "dec")
        rb_hex.setChecked(self.format == "hex")
        rb_bin.setChecked(self.format == "bin")

        fmt_group = QButtonGroup(fmt_widget)
        fmt_group.addButton(rb_dec)
        fmt_group.addButton(rb_hex)
        fmt_group.addButton(rb_bin)

        rb_dec.toggled.connect(lambda ch: self._set_format("dec") if ch else None)
        rb_hex.toggled.connect(lambda ch: self._set_format("hex") if ch else None)
        rb_bin.toggled.connect(lambda ch: self._set_format("bin") if ch else None)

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

        curr_d = [self.history_depth]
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
                self._set_history_depth(nv)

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
        btn_clear_hist.clicked.connect(self.clear_history)
        depth_row.addWidget(btn_clear_hist)

        depth_row.addStretch()
        hist_vbox.addLayout(depth_row)

        if StructureViewMapper.is_sync_history_relevant(self.meta):
            chk_sync = QCheckBox("Синхронно", hist_widget)
            chk_sync.setChecked(bool(self.sync_history))
            chk_sync.setStyleSheet("QCheckBox { color: #000000; font-size: 11px; font-weight: normal; spacing: 6px; }")
            chk_sync.toggled.connect(self._set_sync_history)
            hist_vbox.addWidget(chk_sync)

        hist_action = QWidgetAction(menu)
        hist_action.setDefaultWidget(hist_widget)
        menu.addAction(hist_action)

        menu.addSeparator()

        act_reset_w = menu.addAction("Автоширина столбцов")
        act_reset_w.triggered.connect(self.reset_manual_width)

        pos = anchor_btn.mapToGlobal(anchor_btn.rect().bottomLeft())
        menu.exec(pos)

    def _set_format(self, fmt_type: str):
        self.format = fmt_type
        self.max_seen_val_w = self.MIN_VAL_WIDTH
        self.render_values()

    def _set_sync_history(self, sync_enabled: bool):
        self.sync_history = bool(sync_enabled)
        self._rebuild_grid_with_current_rows()
        self.render_values()

    def _set_history_depth(self, new_depth: int):
        self.history_depth = new_depth
        if new_depth <= 2:
            self.history_expanded = False
        if self.history_model and new_depth > self.history_model.max_depth:
            self.history_model.set_max_depth(new_depth)

        self._rebuild_grid_with_current_rows()
        self.render_values()
        self.depth_changed.emit(self)

    def clear_history(self):
        """Очищает историю карточки, сохраняя заданную пользователем высоту текстовых полей."""
        if self.history_model:
            self.history_model.clear_card(self.view_name, self.card_idx)

        for rw in self.repeat_widgets:
            rw["last_frames"] = []
            rw["text_edit"].clear()
            self._update_repeat_widget_height(rw)

        self.last_rows = StructureViewMapper.build_initial_card_rows(
            self.meta, self.all_structures, self.target_struct_name
        )
        self._rebuild_grid_with_current_rows()
        self.render_values()

    def reset_manual_width(self):
        self.manual_card_width = None
        self.history_expanded = False
        self.max_seen_lbl_w = self.MIN_LABEL_WIDTH
        self.max_seen_val_w = self.MIN_VAL_WIDTH
        self.recalculate_widths()
        self.width_reset_requested.emit(self)

    def _on_manual_resize(self, delta_px: int):
        if self.collapsed:
            return
        min_allowed_w = max(
            180,
            self.max_seen_lbl_w + self.max_seen_val_w + self.CARD_MARGINS_WIDTH + 10
        )
        self.manual_card_width = max(min_allowed_w, self.width() + delta_px)
        self.recalculate_widths()
        self.manual_resized.emit(self)
    # === ФАЙЛ: app/views/structures_display/StructureCardWidget.py (ЧАСТЬ 4 ИЗ 5) ===
    def _clear_grids(self):
        for grid in (self.fixed_grid, self.hist_grid):
            while grid.count():
                item = grid.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.hide()
                    widget.deleteLater()

    def _rebuild_grid_with_current_rows(self):
        self._clear_grids()
        self.inputs, self.label_widgets, self.row_labels_map = self._populate_grid_rows(
            self.last_rows, self.history_depth, self.sync_history
        )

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

    def recalculate_widths(self, cap_to_viewport: bool = False) -> bool:
        depth = max(1, int(self.history_depth))
        hist_cols = max(0, depth - 1)
        has_repeat = len(self.repeat_widgets) > 0

        can_expand = hist_cols > 1 and bool(self.last_rows)
        self.btn_expand_hist.setVisible(can_expand)
        if self.history_expanded and can_expand:
            self.btn_expand_hist.setText("❐")
            self.btn_expand_hist.setToolTip("Вернуть компактную ширину истории карточки")
        else:
            self.btn_expand_hist.setText("☐")
            self.btn_expand_hist.setToolTip("Развернуть историю карточки на всю длину")

        lbl_metrics = QFontMetrics(QFont("Segoe UI", 9, QFont.Weight.Bold))
        val_metrics = QFontMetrics(QFont("monospace", 9))
        row_line_h = max(lbl_metrics.lineSpacing(), val_metrics.lineSpacing())

        max_lbl_w = max(self.MIN_LABEL_WIDTH, self.max_seen_lbl_w)
        if depth > 1:
            max_lbl_w = max(max_lbl_w, lbl_metrics.horizontalAdvance("Параметр") + 10)
        for lbl in self.label_widgets:
            max_lbl_w = max(max_lbl_w, self._max_line_advance(lbl_metrics, lbl.text()) + 14)
        self.max_seen_lbl_w = max_lbl_w

        max_val_w = max(self.MIN_VAL_WIDTH, self.max_seen_val_w)
        for col_idx in range(depth):
            if col_idx == 0:
                hdr_txt = "Тек."
            elif self.sync_history:
                hdr_txt = "0" if col_idx == 1 else f"-{col_idx - 1}"
            else:
                hdr_txt = f"-{col_idx}"
            max_val_w = max(max_val_w, lbl_metrics.horizontalAdvance(hdr_txt) + 12)
        for edits_list in self.inputs.values():
            for edit in edits_list:
                max_val_w = max(max_val_w, self._max_line_advance(val_metrics, edit.text()) + 14)
        for r_info in self.last_rows:
            worst_str = self._estimate_max_text_for_row(r_info, self.format)
            max_val_w = max(max_val_w, self._max_line_advance(val_metrics, worst_str) + 14)
        self.max_seen_val_w = max_val_w

        for lbl in self.label_widgets:
            lbl.setFixedWidth(max_lbl_w)

        for r_info in self.last_rows:
            r_key = r_info["row_key"]
            lbl_w = self.row_labels_map.get(r_key)
            edits_list = self.inputs.get(r_key, [])
            num_lines = max(1, len((lbl_w.text() if lbl_w else "").splitlines()))
            for edit in edits_list:
                num_lines = max(num_lines, len(edit.text().splitlines()))
            target_row_h = 18 if num_lines == 1 else (num_lines * row_line_h + 4)
            if lbl_w is not None and lbl_w.height() != target_row_h:
                lbl_w.setFixedHeight(target_row_h)
            for edit in edits_list:
                if edit.height() != target_row_h:
                    edit.setFixedHeight(target_row_h)

        plain_title = f"{self.base_label.upper()} ● REC" if self.is_logging else self.base_label.upper()
        extra_btn_w = 26 if self.btn_expand_hist.isVisible() else 0
        title_min_w = lbl_metrics.horizontalAdvance(plain_title) + 76 + extra_btn_w

        fixed_part_w = max_lbl_w + self.GRID_SPACING + max_val_w
        hist_content_w = hist_cols * max_val_w + max(0, hist_cols - 1) * self.GRID_SPACING

        visible_hist_cols = hist_cols if self.history_expanded else min(1, hist_cols)
        visible_hist_w = (
            visible_hist_cols * max_val_w + max(0, visible_hist_cols - 1) * self.GRID_SPACING
            if visible_hist_cols > 0 else 0
        )
        total_grid_w = fixed_part_w + (self.GRID_SPACING + visible_hist_w if visible_hist_cols > 0 else 0)
        auto_card_w = max(self.MIN_CARD_WIDTH, title_min_w, total_grid_w + self.CARD_MARGINS_WIDTH)

        new_card_w = self.manual_card_width if self.manual_card_width is not None else auto_card_w

        if cap_to_viewport and self.manual_card_width is None and hist_cols > 0:
            max_viewport_card_w = self._get_max_card_viewport_width(fixed_part_w, self.CARD_MARGINS_WIDTH)
            if new_card_w > max_viewport_card_w:
                new_card_w = max_viewport_card_w

        if hist_cols == 0 or not self.last_rows:
            self.hist_scroll.setVisible(False)
            if self.last_rows:
                curr_col_w = max(max_val_w, new_card_w - max_lbl_w - self.GRID_SPACING - self.CARD_MARGINS_WIDTH)
                for edits_list in self.inputs.values():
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

            for edits_list in self.inputs.values():
                for edit in edits_list:
                    edit.setFixedWidth(col_w)

            self.fixed_widget.adjustSize()
            exact_h = self.fixed_widget.sizeHint().height()
            exact_hist_w = hist_cols * col_w + max(0, hist_cols - 1) * self.GRID_SPACING

            self.hist_widget.setFixedSize(exact_hist_w, exact_h)
            self.hist_scroll.setFixedHeight(exact_h + (11 if need_scrollbar else 0))
            self.hist_scroll.setVisible(True)

        if has_repeat:
            inner_w = max(160, new_card_w - self.CARD_MARGINS_WIDTH + 6)
            for rw in self.repeat_widgets:
                rw["text_edit"].setFixedWidth(inner_w)
            self.repeat_container.setVisible(True)
        else:
            self.repeat_container.setVisible(False)

        if self.minimumWidth() != new_card_w or self.maximumWidth() != new_card_w:
            self.setMinimumWidth(new_card_w)
            self.setMaximumWidth(new_card_w)
            self.updateGeometry()
            return True
        return False

    def _populate_grid_rows(
        self,
        rows_meta: list[dict],
        history_depth: int = 1,
        sync_history: bool = False
    ) -> tuple[dict[str, list[ValueCellLabel]], list[ParamDescriptionLabel], dict[str, ParamDescriptionLabel]]:
        inputs_map = {}
        label_widgets = []
        row_labels_map = {}
        depth = max(1, int(history_depth))

        if not rows_meta:
            empty_lbl = QLabel("Ожидание данных...", parent=self.fixed_widget)
            empty_lbl.setStyleSheet("color: #777777; font-style: italic; font-weight: normal;")
            self.fixed_grid.addWidget(empty_lbl, 0, 0)
            empty_lbl.show()
            return inputs_map, label_widgets, row_labels_map

        row_offset = 0
        if depth > 1:
            hdr_param = QLabel("Параметр", parent=self.fixed_widget)
            hdr_param.setFixedHeight(16)
            hdr_param.setStyleSheet("color: #666666; font-size: 10px; font-weight: bold;")
            self.fixed_grid.addWidget(hdr_param, 0, 0)
            hdr_param.show()

            hdr_curr = QLabel("Тек.", parent=self.fixed_widget)
            hdr_curr.setFixedHeight(16)
            hdr_curr.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hdr_curr.setStyleSheet("color: #1D6477; font-size: 10px; font-weight: bold;")
            self.fixed_grid.addWidget(hdr_curr, 0, 1)
            hdr_curr.show()

            for col_idx in range(1, depth):
                col_title = ("0" if col_idx == 1 else f"-{col_idx - 1}") if sync_history else f"-{col_idx}"
                hdr_col = QLabel(col_title, parent=self.hist_widget)
                hdr_col.setFixedHeight(16)
                hdr_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
                hdr_col.setStyleSheet("color: #777777; font-size: 10px; font-weight: normal;")
                self.hist_grid.addWidget(hdr_col, 0, col_idx - 1)
                hdr_col.show()
            row_offset = 1

        for idx, r_info in enumerate(rows_meta):
            grid_row = idx + row_offset
            row_key = r_info["row_key"]
            display_label = r_info["display_label"]
            description = r_info.get("description", "")
            is_bit = r_info.get("is_bit", False)

            lbl_name = ParamDescriptionLabel(display_label, description, is_bit=is_bit, parent=self.fixed_widget)
            lbl_name.setFixedHeight(18)
            lbl_name.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            eff_color = StructureViewMapper.resolve_effective_row_color(
                r_info, r_info.get("value"), self.colors_palette
            )
            lbl_name.apply_background_color(eff_color)

            self.fixed_grid.addWidget(lbl_name, grid_row, 0)
            lbl_name.show()
            label_widgets.append(lbl_name)
            row_labels_map[row_key] = lbl_name

            row_edits = []
            for col_idx in range(depth):
                cell_parent = self.fixed_widget if col_idx == 0 else self.hist_widget
                val_input = ValueCellLabel("—", is_current=(col_idx == 0), parent=cell_parent)
                val_input.setFixedHeight(18)
                if col_idx == 0:
                    self.fixed_grid.addWidget(val_input, grid_row, 1)
                else:
                    self.hist_grid.addWidget(val_input, grid_row, col_idx - 1)
                val_input.show()
                row_edits.append(val_input)

            inputs_map[row_key] = row_edits

        return inputs_map, label_widgets, row_labels_map
    # === ФАЙЛ: app/views/structures_display/StructureCardWidget.py (ЧАСТЬ 5 ИЗ 5 — КОНЕЦ ФАЙЛА) ===
    def _handle_repeat_text_resize(self, rw: dict, delta_y: int):
        line_h = rw["line_h"]
        min_h = line_h + 6
        curr_h = rw["text_edit"].height()
        rw["manual_height"] = max(min_h, curr_h + delta_y)
        self._update_repeat_widget_height(rw)

    def _update_repeat_widget_height(self, rw: dict):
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
            self.updateGeometry()

        if not grip.isVisible():
            grip.setVisible(True)

    def _build_repeat_widgets(self) -> list[dict]:
        self.repeat_vbox.setSpacing(0)
        self.repeat_vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        repeat_widgets = []
        mono_font = QFont("Courier New", 9)
        line_h = QFontMetrics(mono_font).lineSpacing()

        for item in self.meta.get("items", []):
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
                lbl = QLabel(lbl_text, self.repeat_container)
                lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
                lbl.setStyleSheet("color: #1D6477; font-size: 11px; font-weight: bold; margin-top: 2px; margin-bottom: 2px;")
                self.repeat_vbox.addWidget(lbl, 0, Qt.AlignmentFlag.AlignTop)

            te = QPlainTextEdit(self.repeat_container)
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
            self.repeat_vbox.addWidget(te, 0, Qt.AlignmentFlag.AlignTop)

            grip = RepeatTextResizeGrip(self.repeat_container)
            grip.setVisible(True)
            self.repeat_vbox.addWidget(grip, 0, Qt.AlignmentFlag.AlignTop)

            rw_entry = {
                "block_id": block_id,
                "label": lbl_text,
                "max_lines": max_lines,
                "line_h": line_h,
                "manual_height": None,
                "exclude_set": exclude_set,
                "text_edit": te,
                "resize_grip": grip,
                "last_frames": []
            }
            self._update_repeat_widget_height(rw_entry)
            grip.resized.connect(lambda dy, entry=rw_entry: self._handle_repeat_text_resize(entry, dy))
            repeat_widgets.append(rw_entry)

        return repeat_widgets

    def start_logging(self, log_path, log_manager) -> bool:
        headers = [r.get("display_label") or r.get("param_name", "") for r in self.last_rows]
        if headers and not log_manager.write_card_log_header(log_path, headers):
            return False
        self.is_logging = True
        self.log_file_path = log_path
        self.log_headers = list(headers)
        self.title_lbl.setText(f"{self.base_label.upper()} <span style='color:#D9534F;'>● REC</span>")
        self.recalculate_widths()
        return True

    def stop_logging(self):
        self.is_logging = False
        self.log_file_path = None
        self.log_headers = []
        self.title_lbl.setText(self.base_label.upper())
        self.recalculate_widths()

    def _record_log_line(self, effective_rows: list[dict], log_manager):
        if not self.is_logging or not self.log_file_path:
            return

        current_headers = [
            " ".join(str(r.get("display_label") or r.get("param_name", "")).splitlines()).strip()
            for r in effective_rows
        ]
        if not self.log_headers:
            if not log_manager.write_card_log_header(self.log_file_path, current_headers):
                return
            self.log_headers = list(current_headers)

        row_by_header = {}
        for r_info in effective_rows:
            hdr = " ".join(str(r_info.get("display_label") or r_info.get("param_name", "")).splitlines()).strip()
            val = r_info.get("value")
            if val is not None:
                raw_formatted = StructureViewMapper.format_value(
                    val, r_info["type"], self.format, r_info.get("values_map", {})
                )
                row_by_header[hdr] = " ".join(str(raw_formatted).splitlines()).strip()
            else:
                row_by_header[hdr] = "—"

        ordered_values = [row_by_header.get(h, "—") for h in self.log_headers]
        ts_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        log_manager.append_card_log_row(self.log_file_path, ts_str, ordered_values)

    def render_values(self) -> bool:
        is_accumulating = StructureViewMapper.is_sync_history_relevant(self.meta)
        branch_key = StructureViewMapper.get_card_branch_key(self.meta, self.last_rows)

        for r_info in self.last_rows:
            r_key = r_info["row_key"]
            p_name = r_info.get("param_name", "")
            edits_list = self.inputs.get(r_key, [])
            if not edits_list:
                continue

            hist_values = []
            if self.history_model and p_name:
                if is_accumulating:
                    hist_values = self.history_model.get_persistent_history(
                        self.view_name, self.card_idx, p_name, self.history_depth, sync_history=self.sync_history
                    )
                else:
                    hist_values = self.history_model.get_dynamic_history(
                        self.view_name, self.card_idx, p_name, self.history_depth, branch_key=branch_key
                    )
            elif r_info.get("value") is not None:
                hist_values = [r_info["value"]]

            current_val = hist_values[0] if hist_values else r_info.get("value")
            lbl_widget = self.row_labels_map.get(r_key)
            if lbl_widget is not None:
                lbl_widget._base_text = r_info["display_label"]
                lbl_widget.set_description(r_info.get("description", ""))
                eff_color = StructureViewMapper.resolve_effective_row_color(
                    r_info, current_val, self.colors_palette
                )
                lbl_widget.apply_background_color(eff_color)

            for col_idx, edit_widget in enumerate(edits_list):
                if col_idx < len(hist_values) and hist_values[col_idx] is not None:
                    formatted = StructureViewMapper.format_value(
                        hist_values[col_idx],
                        r_info["type"],
                        self.format,
                        r_info.get("values_map", {})
                    )
                    edit_widget.setText(formatted)
                else:
                    edit_widget.setText("—")

        res = self.recalculate_widths()

        for rw in self.repeat_widgets:
            b_id = rw["block_id"]
            frames = (
                self.history_model.get_repeat_history(self.view_name, self.card_idx, b_id, self.history_depth)
                if self.history_model else rw.get("last_frames", [])
            )
            rw["last_frames"] = frames
            txt = StructureViewMapper.format_repeat_history_text(frames, self.format, rw["exclude_set"])
            if rw["text_edit"].toPlainText() != txt:
                rw["text_edit"].setPlainText(txt)
            self._update_repeat_widget_height(rw)

        return res

    def apply_packet_data(self, unpacked_data: dict, unpacked_palette: Optional[dict], log_manager):
        if not self.is_visible_cfg:
            return

        if isinstance(unpacked_palette, dict) and unpacked_palette:
            merged_palette = dict(unpacked_palette)
            merged_palette.update(self.colors_palette or {})
            self.colors_palette = merged_palette

        is_persistent = bool(self.meta.get("persistent", False))
        is_accumulating = StructureViewMapper.is_sync_history_relevant(self.meta)

        new_rows = StructureViewMapper.resolve_card_rows_from_data(self.meta, unpacked_data)
        repeat_entries = StructureViewMapper.resolve_card_repeat_entries(self.meta, unpacked_data)
        has_data = len(new_rows) > 0 or len(repeat_entries) > 0

        if self.show_mode == "on_data" and not is_persistent:
            if self.has_active_data != has_data:
                self.has_active_data = has_data
                self.visibility_changed.emit(self)
            if not has_data:
                return

        if not has_data:
            return

        if new_rows:
            if is_accumulating:
                merged_rows = list(self.last_rows)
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
                    self.history_model.record_persistent_step(
                        self.view_name, self.card_idx, all_card_params, present_values
                    )
            else:
                effective_rows = new_rows
                if self.history_model:
                    branch_key = StructureViewMapper.get_card_branch_key(self.meta, new_rows)
                    values_by_param = {r["param_name"]: r["value"] for r in new_rows}
                    self.history_model.record_dynamic_frame(
                        self.view_name, self.card_idx, values_by_param, branch_key=branch_key
                    )

            old_keys = [r["row_key"] for r in self.last_rows]
            new_keys = [r["row_key"] for r in effective_rows]

            if old_keys != new_keys:
                self._rebuild_grid_with_current_rows()

            self.last_rows = effective_rows
        else:
            effective_rows = self.last_rows

        if repeat_entries:
            ts_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
            for rep in repeat_entries:
                frame_entry = {
                    "timestamp": ts_str,
                    "records": rep["records"],
                    "trailing_bytes": rep["trailing_bytes"]
                }
                if self.history_model:
                    self.history_model.record_repeat_frame(
                        self.view_name, self.card_idx, rep["block_id"], frame_entry
                    )
                else:
                    for rw in self.repeat_widgets:
                        if rw["block_id"] == rep["block_id"]:
                            rw["last_frames"] = ([frame_entry] + rw.get("last_frames", []))[:self.history_depth]

        self.render_values()
        if effective_rows:
            self._record_log_line(effective_rows, log_manager)
