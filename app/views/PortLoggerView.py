from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QToolButton,
    QFrame, QGridLayout, QSizePolicy, QMessageBox, QTableView, QHeaderView, QComboBox, QAbstractItemView)
from PyQt6.QtCore import Qt, QAbstractTableModel, QModelIndex, QTimer, QSettings, QSize, QPointF, QRectF
from PyQt6.QtGui import QFont, QColor, QShortcut, QKeySequence, QIcon, QPixmap, QPainter, QPolygonF
from PyQt6.QtWidgets import QApplication
from app.models.managers.LogManager import LogManager
from app.models.PortLogStorage import PortLogStorage
from app.views.structures_display.log_dialogs import CardLogNameDialog


def _toolbar_icon(kind, color='#333333'):
    pixmap = QPixmap(40, 40)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    if kind == 'record':
        painter.drawEllipse(QRectF(8, 8, 24, 24))
    elif kind == 'stop':
        painter.drawRoundedRect(QRectF(9, 9, 22, 22), 2, 2)
    elif kind == 'pause':
        for x in (10, 23):
            painter.drawRoundedRect(QRectF(x, 7, 7, 26), 1, 1)
    elif kind == 'play':
        painter.drawPolygon(QPolygonF([QPointF(12, 6), QPointF(33, 20), QPointF(12, 34)]))
    elif kind == 'clear':
        painter.drawRoundedRect(QRectF(11, 13, 18, 21), 2, 2)
        painter.drawRect(QRectF(8, 8, 24, 3))
        painter.drawRect(QRectF(16, 5, 8, 3))
    painter.end()
    return QIcon(pixmap)


class PortLogTableModel(QAbstractTableModel):
    def __init__(self, storage, parent):
        super().__init__(parent)
        self.storage = storage
        self.count = 0
        self.first_id = storage.first_id

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.count

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else 1

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ForegroundRole):
            return None
        try:
            line = self.storage.line(index.row())
        except (OSError, ValueError):
            line = 'Ошибка чтения истории'
        if role == Qt.ItemDataRole.DisplayRole:
            return line
        tag = line.partition('] ')[2].partition(']')[0]
        return QColor({'[OUT':'#0000FF','[IN':'#008000','[ERR':'#FF0000','[SYS':'#808080'}.get(tag,'#000000'))

    def refresh(self):
        count = len(self.storage)
        if self.first_id != self.storage.first_id:
            self.beginResetModel()
            self.first_id = self.storage.first_id
            self.count = count
            self.endResetModel()
        elif count > self.count:
            self.beginInsertRows(QModelIndex(), self.count, count-1)
            self.count = count
            self.endInsertRows()

    def reset(self):
        self.beginResetModel()
        self.count = 0
        self.first_id = self.storage.first_id
        self.endResetModel()


class PortLoggerView(QWidget):
    def __init__(self, parent=None, log_manager=None):
        super().__init__(parent)
        self.log_manager = log_manager or LogManager()
        self.storage = PortLogStorage(self.log_manager.logs_dir)
        self.paused = False
        self.failed = False
        self.settings = QSettings('ComDebug', 'PortLogger')
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        self.border_frame = QFrame()
        self.border_frame.setObjectName("portLoggerFrame")
        self.border_frame.setStyleSheet("""
            QFrame#portLoggerFrame {
                border: 1px solid #CCCCCC;
                border-radius: 3px;
                background-color: #FAFAFA;
            }
            QLabel {
                border: none;
                background-color: transparent;
            }
            QToolButton {
                border: 1px solid #999999;
                border-radius: 2px;
                background-color: #EAEAEA;
                color: #222222;
                font-size: 11px;
            }
            QToolButton:hover {
                border-color: #666666;
                background-color: #DFDFDF;
            }
            QToolButton:disabled {
                background-color: #F3F3F3;
                border-color: #D5D5D5;
            }
            QToolButton:pressed, QToolButton:checked {
                border-color: #444444;
                background-color: #D5D5D5;
            }
        """)

        inner = QVBoxLayout(self.border_frame)
        inner.setContentsMargins(10, 10, 10, 10)
        inner.setSpacing(6)
        self.main_layout.addWidget(self.border_frame)
        header = QHBoxLayout()
        title = QLabel('Монитор трафика (HEX):')
        title.setStyleSheet('font-weight: bold; color: #333333;')
        header.addWidget(title)
        header.addStretch()
        self.frequency = QComboBox()
        for ms in (20, 50, 100, 200, 500, 1000, 2000):
            self.frequency.addItem(f'{1000/ms:g} Гц', ms)
        try:
            interval = int(self.settings.value('interval', 100))
        except (ValueError, TypeError):
            interval = 100
        self.frequency.setCurrentIndex(max(0, self.frequency.findData(interval)) if interval in (20,50,100,200,500,1000,2000) else 2)
        inner.addLayout(header)
        self.model = PortLogTableModel(self.storage, self)
        self.table = QTableView(self)
        self.table.setModel(self.model)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerItem)
        self.table.setFont(QFont('Courier New', 10))
        self.table.setStyleSheet('background-color: #FFFFFF; color: #000000; border: 1px solid #D1D1D1;')
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.horizontalHeader().hide()
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.table.verticalHeader().setDefaultSectionSize(22)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.icons = {kind: _toolbar_icon(kind, '#C62828' if kind == 'record' else '#333333')
                      for kind in ('record', 'stop', 'pause', 'play', 'clear')}
        buttons = QHBoxLayout()
        buttons.setSpacing(8)

        def group(title):
            layout = QVBoxLayout()
            layout.setSpacing(2)
            layout.addWidget(QLabel(title), alignment=Qt.AlignmentFlag.AlignLeft)
            row = QHBoxLayout()
            row.setSpacing(3)
            row.setAlignment(Qt.AlignmentFlag.AlignLeft)
            layout.addLayout(row)
            buttons.addLayout(layout)
            return row

        def tool(row, kind, tooltip, callback, checkable=False):
            button = QToolButton(self)
            button.setFixedSize(32, 32)
            button.setIconSize(QSize(20, 20))
            button.setIcon(self.icons[kind])
            button.setToolTip(tooltip)
            button.setAccessibleName(tooltip)
            button.setCheckable(checkable)
            button.clicked.connect(callback)
            row.addWidget(button)
            return button

        display = group('Отображение')
        self.pause_button = tool(display, 'pause', 'Пауза отображения', self.toggle_pause, True)
        self.clear_button = tool(display, 'clear', 'Очистить журнал', self.clear_log)
        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.VLine)
        separator.setStyleSheet('border: none; background-color: #CCCCCC;')
        separator.setFixedWidth(1)
        buttons.addWidget(separator)
        record = group('Запись в файл')
        self.save_button = tool(record, 'record', 'Начать запись', self.save_log_to_file)
        self.record_pause_button = tool(record, 'pause', 'Пауза записи', self.toggle_record_pause, True)
        self.stop_button = tool(record, 'stop', 'Стоп записи', self.stop_recording)
        buttons.addStretch()
        limits = QGridLayout()
        limits.setContentsMargins(0, 0, 0, 0)
        limits.setHorizontalSpacing(8)
        limits.setVerticalSpacing(4)
        self.limit = QComboBox()
        for mb in (10,25,50,100,250,500,1024):
            self.limit.addItem(f'{mb} МиБ', mb)
        try:
            mb = int(self.settings.value('archive_mb',100))
        except (ValueError,TypeError):
            mb = 100
        self.limit.setCurrentIndex(max(0,self.limit.findData(mb)))
        self.storage.set_limit(self.limit.currentData()*1024**2)
        self.limit.currentIndexChanged.connect(self.change_limit)
        for row, (caption, combo) in enumerate((("Частота обновления:", self.frequency),
                                                ("Лимит истории:", self.limit))):
            label = QLabel(caption)
            label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            limits.addWidget(label, row, 0)
            limits.addWidget(combo, row, 1)
        width = max(self.frequency.sizeHint().width(), self.limit.sizeHint().width(), 96)
        height = max(self.frequency.sizeHint().height(), self.limit.sizeHint().height())
        for combo in (self.frequency, self.limit):
            combo.setFixedSize(width, height)
        buttons.addLayout(limits)
        inner.addLayout(buttons)
        inner.addWidget(self.table)
        self.status = QLabel('')
        inner.addWidget(self.status)
        self.record_status = QLabel('Файл записи: —')
        self.record_info = QWidget(self)
        record_row = QHBoxLayout(self.record_info)
        record_row.setContentsMargins(0, 0, 0, 0)
        self.record_status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        record_row.addWidget(self.record_status, 1)
        self.record_size_label = QLabel("Размер файла: 0 Б")
        self.record_size_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        record_row.addWidget(self.record_size_label)
        inner.addWidget(self.record_info)
        self.record_path = None
        self.update_record_controls()
        self.shortcut = QShortcut(QKeySequence.StandardKey.Copy, self.table)
        self.shortcut.activated.connect(self.copy_selection)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.frequency.currentIndexChanged.connect(self.change_frequency)
        self.change_frequency()
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def change_frequency(self):
        interval = self.frequency.currentData()
        self.settings.setValue('interval', interval)
        self.timer.start(interval)

    def append_log(self, timestamp, direction, hex_data):
        if self.failed:
            return
        try:
            self.storage.append(timestamp, direction, hex_data)
        except OSError as exc:
            self.failed = True
            self.status.setText(f'Архивирование остановлено: {exc}. Новые записи не сохраняются.')

    def refresh(self):
        try:
            self.storage.refresh_record_size()
        except OSError as exc:
            self.storage.record_error = str(exc)
            try:
                self.storage.stop_recording()
            except OSError:
                pass
        self.update_record_controls()
        if self.storage.record_error:
            error,self.storage.record_error=self.storage.record_error,None
            QMessageBox.critical(self,'Ошибка записи',error)
        if self.model.first_id != self.storage.first_id and self.paused:
            self.model.refresh()
        if not self.paused and self.isVisible():
            bar = self.table.verticalScrollBar()
            follow = bar.value() >= bar.maximum()
            old_id = self.model.first_id + bar.value()
            self.model.refresh()
            if not follow:
                bar.setValue(max(0,old_id-self.storage.first_id))
            if follow:
                self.table.scrollToBottom()
        if not self.failed:
            self.status.setText(f"Всего: {len(self.storage)} | В буфере: {len(self.storage.recent)} | Архив: {self.storage.archive_bytes/1024**2:.2f} МиБ | {'Пауза отображения' if self.paused else 'Отображение активно'}")

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_button.setChecked(self.paused)
        self.pause_button.setIcon(self.icons['play' if self.paused else 'pause'])
        tooltip = 'Продолжить отображение' if self.paused else 'Пауза отображения'
        self.pause_button.setToolTip(tooltip)
        self.pause_button.setAccessibleName(tooltip)
        if not self.paused:
            self.refresh()

    def update_record_controls(self):
        active = self.storage.recording is not None
        paused = self.storage.record_paused
        self.save_button.setEnabled(not active)
        self.stop_button.setEnabled(active)
        self.record_pause_button.setEnabled(active)
        self.record_pause_button.setChecked(paused)
        self.record_pause_button.setIcon(self.icons['play' if paused else 'pause'])
        tooltip = 'Продолжить запись' if paused else 'Пауза записи'
        self.record_pause_button.setToolTip(tooltip)
        self.record_pause_button.setAccessibleName(tooltip)
        self.record_info.setVisible(active)
        if not active:
            return
        size = self.storage.record_size
        value = float(size)
        unit = 'Б'
        for next_unit in ('КиБ', 'МиБ', 'ГиБ', 'ТиБ'):
            if value < 1024:
                break
            value /= 1024
            unit = next_unit
        formatted = f'{size} Б' if unit == 'Б' else f'{value:.2f} {unit}'
        state = 'Пауза записи' if paused else 'Запись'
        from pathlib import Path
        filename = Path(self.record_path).name if self.record_path else '—'
        self.record_status.setText(f'Файл записи: {filename} | {state}')
        self.record_size_label.setText(f'Размер файла: {formatted}')
        self.record_status.setToolTip(str(self.record_path or ''))

    def toggle_record_pause(self):
        try:
            self.storage.toggle_record_pause()
        except OSError as exc:
            self.storage.record_error = str(exc)
            try:
                self.storage.stop_recording()
            except OSError:
                pass
        self.refresh()

    def copy_selection(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if len(rows) > 3000:
            QMessageBox.warning(self, 'Копирование', 'Выберите до 3000 записей или сохраните журнал целиком.')
            return
        QApplication.clipboard().setText('\n'.join(self.storage.line(row) for row in rows))

    def clear_log(self):
        if QMessageBox.question(self, 'Очистка', 'Удалить историю текущей сессии?') != QMessageBox.StandardButton.Yes:
            return
        try:
            self.storage.clear()
            self.model.reset()
            self.failed = False
        except OSError as exc:
            self.failed = True
            self.status.setText(str(exc))

    def stop_recording(self):
        try:
            self.storage.stop_recording()
        except OSError as exc:
            QMessageBox.critical(self, 'Ошибка записи', str(exc))
        self.update_record_controls()

    def save_log_to_file(self):
        if self.storage.recording is not None:
            return
        base, limit = self.log_manager.prepare_card_log_naming('COM', 'History')
        dialog = CardLogNameDialog(base, limit, self)
        dialog.btn_cancel.setText('Отмена')
        try:
            if not dialog.exec():
                return
            target = self.log_manager.build_card_log_path(base, dialog.user_prefix)
        finally:
            dialog.deleteLater()
        try:
            self.storage.start_recording(target)
            self.record_path = target
            self.update_record_controls()
        except OSError as exc:
            QMessageBox.critical(self, 'Ошибка сохранения', str(exc))

    def change_limit(self):
        try:
            self.storage.set_limit(self.limit.currentData()*1024**2)
            self.settings.setValue('archive_mb',self.limit.currentData())
            self.refresh()
        except OSError as exc:
            QMessageBox.critical(self,'Ошибка архива',str(exc))

    def shutdown(self):
        self.timer.stop()
        try:
            self.storage.stop_recording()
            self.storage.flush()
        except OSError as exc:
            print(f'Ошибка завершения журнала: {exc}')
