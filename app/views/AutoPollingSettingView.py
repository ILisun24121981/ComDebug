from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QTableWidget, QTableWidgetItem, QPushButton, QHeaderView, QDialogButtonBox,
    QSpinBox, QMessageBox, QAbstractItemView)
from PyQt6.QtCore import Qt
from app.models.AutoPollingModel import AutoPollingModel


class AutoPollingSettingView(QDialog):
    def __init__(self, saved_patterns, current_config, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Настройка автоматического опроса')
        self.resize(680, 440)
        self.final_configuration = {}
        layout = QVBoxLayout(self)
        row = QHBoxLayout(); layout.addLayout(row)
        self.commands = QComboBox(); self.commands.addItems(saved_patterns)
        row.addWidget(self.commands, 1)
        add = QPushButton('Добавить'); row.addWidget(add)
        add.clicked.connect(lambda: self._add(dict(name=self.commands.currentText(), enabled=True, interval_ms=100, timeout_ms=1500)) if self.commands.currentText() else None)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['Вкл.', 'Команда', 'Пауза, мс', 'Тайм-аут, мс'])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        layout.addWidget(self.table)
        row = QHBoxLayout(); layout.addLayout(row)
        for title, action in [('↑', lambda: self._move(-1)), ('↓', lambda: self._move(1)), ('Дублировать', self._duplicate), ('Удалить', self._remove)]:
            b = QPushButton(title); b.clicked.connect(action); row.addWidget(b)
        row.addStretch()
        row = QHBoxLayout(); layout.addLayout(row)
        row.addWidget(QLabel('Дополнительная пауза между циклами, мс:'))
        self.cycle = QSpinBox(); self.cycle.setRange(0, 120000)
        mode = current_config.get('mode', 'fixed')
        self.cycle.setValue(current_config.get('chain_delay_ms', 0) if mode in ('chain','sequence') else 0)
        row.addWidget(self.cycle)
        model = AutoPollingModel(); model.update_configuration(mode, current_config.get('global_interval_ms',2000), current_config.get('chain_delay_ms',5000), current_config.get('patterns',{}))
        steps = model.get_steps()
        if mode == 'chain':
            active = [s for s in steps if s.get('enabled',True)]
            if active: active[-1]['interval_ms'] = 0
        for s in steps: self._add(s)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def _add(self, s, index=None):
        r = self.table.rowCount() if index is None else index
        self.table.insertRow(r)
        check = QTableWidgetItem(); check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
        check.setCheckState(Qt.CheckState.Checked if s.get('enabled',True) else Qt.CheckState.Unchecked)
        self.table.setItem(r,0,check)
        name = QTableWidgetItem(s['name']); name.setFlags(name.flags() & ~Qt.ItemFlag.ItemIsEditable); self.table.setItem(r,1,name)
        for col,key,default in [(2,'interval_ms',100),(3,'timeout_ms',1500)]: self.table.setItem(r,col,QTableWidgetItem(str(s.get(key,default))))
        self.table.selectRow(r)

    def _move(self, delta):
        r = self.table.currentRow(); target = r+delta
        if r < 0 or not 0 <= target < self.table.rowCount(): return
        items = [self.table.takeItem(r,c) for c in range(4)]
        self.table.removeRow(r); self.table.insertRow(target)
        for c,item in enumerate(items): self.table.setItem(target,c,item)
        self.table.selectRow(target)

    def _remove(self):
        r = self.table.currentRow()
        if r >= 0: self.table.removeRow(r)

    def _read(self,r):
        delay = int(self.table.item(r,2).text()); timeout = int(self.table.item(r,3).text())
        if not 0 <= delay <= 120000 or not 10 <= timeout <= 120000: raise ValueError('Пауза: 0–120000 мс; тайм-аут: 10–120000 мс.')
        return dict(name=self.table.item(r,1).text(), enabled=self.table.item(r,0).checkState()==Qt.CheckState.Checked, interval_ms=delay, timeout_ms=timeout)

    def _duplicate(self):
        r = self.table.currentRow()
        if r >= 0:
            try: self._add(self._read(r),r+1)
            except ValueError as e: QMessageBox.warning(self,'Ошибка',str(e))

    def _save(self):
        try: steps = [self._read(r) for r in range(self.table.rowCount())]
        except ValueError as e: QMessageBox.warning(self,'Ошибка',str(e)); return
        if not any(s['enabled'] for s in steps): QMessageBox.warning(self,'Ошибка','Выберите хотя бы одну команду.'); return
        self.final_configuration = dict(mode='sequence',global_interval_ms=0,chain_delay_ms=self.cycle.value(),patterns=steps)
        self.accept()

    def get_user_configuration(self): return self.final_configuration
