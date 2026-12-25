from PyQt6.QtCore import QObject, QSignalBlocker, QEvent
from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QComboBox, QDialogButtonBox, QMessageBox, QInputDialog
from app.models.managers.PresetsManager import PresetsManager
from app.models.PresetModel import PresetModel

class PresetController(QObject):
    def __init__(self, root):
        super().__init__(root.main_window)
        self.root = root; self.view = root.main_window.preset_view
        self.auto = root.set_auto_patterns_controller; self.display = root.set_cmd_data_view_controller
        self.engine = root.auto_polling_controller; self.manager = PresetsManager()
        self.protocol = ''; self.data = {}; self.busy = False; self.active = False; self.owned_window = None
        self.view.combo.currentIndexChanged.connect(self.select)
        self.view.new.clicked.connect(self.create)
        self.view.edit.clicked.connect(self.edit)
        self.view.start.clicked.connect(self.start)
        self.view.stop.clicked.connect(self.stop)
        self.engine.state_changed.connect(self.sync)
        for c in (self.auto,self.display):
            c.view.combo_patterns.currentTextChanged.connect(self.lower_changed)
            c.view.mode_radio_changed.connect(self.lower_changed)
        self.root.main_window.com_port_view.protocol_combobox.currentIndexChanged.connect(self._protocol_index_changed)

    def error(self, exc):
        QMessageBox.warning(self.view,'Предустановки',str(exc))

    def _protocol_index_changed(self, index):
        combo = self.root.main_window.com_port_view.protocol_combobox
        protocol = combo.itemData(index) if index >= 0 else None
        if protocol is not None:
            self.protocol_changed(protocol)

    def protocol_changed(self, protocol):
        self.busy = True
        try:
            for c in (self.root.send_cmd_controller,self.auto,self.display): c.configure_for_protocol(protocol)
        finally: self.busy = False
        self.configure(protocol)

    def configure(self, protocol):
        same_protocol = self.protocol == protocol
        previous = self.view.combo.currentData() if same_protocol else None
        self.protocol = protocol
        try: self.data = self.manager.load(protocol)
        except Exception as exc:
            self.data = {}; self.error(exc)
        names = self.data.get('presets', {})
        self.refresh(previous if same_protocol and (previous is None or previous in names) else self.data.get('last_started_preset',''))

    def refresh(self, name=''):
        with QSignalBlocker(self.view.combo):
            self.view.combo.clear(); self.view.combo.addItem('—', None)
            for preset_name in sorted(self.data.get('presets',{}), key=str.casefold):
                self.view.combo.addItem(preset_name, preset_name)
            self.view.combo.setCurrentIndex(self.view.combo.findData(name) if name in self.data.get('presets',{}) else 0)
        self.select(self.view.combo.currentText())

    def names(self):
        return self.auto._get_clean_pattern_names(), self.display.cmd_view_manager.load_pattern_names(self.protocol)

    def pair(self):
        return self.data.get('presets',{}).get(self.view.combo.currentData())

    def valid(self, pair):
        a,d = self.names()
        return bool(pair and pair['auto_polling'] in a and pair['display'] in d)

    def select(self, name):
        if self.busy or self.active: return
        pair = self.pair()
        if self.valid(pair) and not self.engine.is_running:
            self.busy = True
            try:
                for c,k in ((self.auto,'auto_polling'),(self.display,'display')):
                    c._block_radio_handler = True
                    try:
                        c.view.radio_saved.setChecked(True); c.view.set_saved_mode_view()
                        c._select_combo_name_silently(pair[k])
                    finally: c._block_radio_handler = False
                    c._handle_combo_changed(pair[k])
            finally: self.busy = False
        self.sync()

    def lower_changed(self, *_):
        if self.busy or self.active: return
        pair = self.pair()
        if pair and any(not c.view.radio_saved.isChecked() or c.view.combo_patterns.currentText()!=pair[k] for c,k in ((self.auto,'auto_polling'),(self.display,'display'))):
            with QSignalBlocker(self.view.combo): self.view.combo.setCurrentIndex(0)
        self.sync()

    def persist(self, data, name):
        self.manager.save(self.protocol,data); self.data = data; self.refresh(name)

    def form(self, pair, old='', editable=False):
        dialog = QDialog(self.view); dialog.setWindowTitle('Предустановка')
        layout = QFormLayout(dialog); name = QLineEdit(old); layout.addRow('Название:',name)
        a,d = self.names(); ac=QComboBox(); dc=QComboBox()
        ac.addItems(a); dc.addItems(d); ac.setCurrentText(pair['auto_polling']); dc.setCurrentText(pair['display'])
        ac.setEnabled(editable); dc.setEnabled(editable)
        layout.addRow('Автоопрос:',ac); layout.addRow('Отображение:',dc)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); layout.addRow(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted: return
        n=name.text().strip()
        if not n or n == '—' or (n!=old and n in self.data.get('presets',{})): raise ValueError('Введите уникальное непустое название')
        model=PresetModel(ac.currentText(),dc.currentText())
        value={'auto_polling':model.auto_polling,'display':model.display}
        if not self.valid(value): raise ValueError('Выберите сохранённые шаблоны')
        return n,value

    def create(self):
        try:
            if self.engine.is_running: raise ValueError('Сначала остановите автоопрос')
            if not all(c.view.radio_saved.isChecked() for c in (self.auto,self.display)): raise ValueError('Сначала сохраните оба шаблона')
            pair={'auto_polling':self.auto.view.combo_patterns.currentText(),'display':self.display.view.combo_patterns.currentText()}
            if not self.valid(pair): raise ValueError('Выберите оба сохранённых шаблона')
            result=self.form(pair)
            if result:
                n,value=result; data=self.manager.load(self.protocol); data['presets'][n]=value; self.persist(data,n)
        except Exception as exc: self.error(exc)
        finally: self.view.saved.setChecked(True)

    def edit(self):
        try:
            old=self.view.combo.currentText(); pair=self.pair()
            if not pair: return
            action,ok=QInputDialog.getItem(self.view,'Редактирование','Действие:', ['Изменить','Дублировать','Удалить'],0,False)
            if not ok: return
            data=self.manager.load(self.protocol)
            if action=='Удалить':
                if QMessageBox.question(self.view,'Удаление',f'Удалить «{old}»?')!=QMessageBox.StandardButton.Yes: return
                del data['presets'][old]; n=''
                if data.get('last_started_preset')==old: data['last_started_preset']=''
            else:
                result=self.form(pair,old if action=='Изменить' else '',True)
                if not result: return
                n,value=result
                if action=='Изменить':
                    del data['presets'][old]
                    if data.get('last_started_preset')==old: data['last_started_preset']=n
                data['presets'][n]=value
            self.persist(data,n)
        except Exception as exc: self.error(exc)

    def start(self):
        if self.active: self.engine.toggle_pause(); return
        if self.engine.is_running or not self.root.com_port_controller.model.is_connected(): return
        pair=self.pair()
        if not self.valid(pair): return
        try:
            existing=self.display.live_display_dialog
            if existing is not None and existing.isVisible(): raise ValueError('Закройте текущее окно отображения перед запуском предустановки')
            self.select(self.view.combo.currentText())
            self.display.open_telemetry_display_window()
            window=self.display.live_display_dialog
            if window is None or not window.isVisible(): raise ValueError('Не удалось открыть отображение')
            self.owned_window=window; window.installEventFilter(self)
            self.busy=True
            try: self.auto._handle_start_clicked()
            finally: self.busy=False
            self.active=self.engine.is_running
            if not self.engine.is_running: raise ValueError('Не удалось запустить автоопрос')
            data=self.manager.load(self.protocol); data['last_started_preset']=self.view.combo.currentText(); self.manager.save(self.protocol,data); self.data=data
        except Exception as exc:
            self.stop(); self.error(exc)
        self.sync()

    def eventFilter(self,obj,event):
        if obj is self.owned_window and event.type()==QEvent.Type.Close:
            self.owned_window=None
            if self.active: self.engine.handle_stop_execution()
        return False

    def stop(self):
        was_active=self.active; self.active=False
        window=self.owned_window; self.owned_window=None
        if was_active: self.engine.handle_stop_execution()
        if window is not None: window.removeEventFilter(self); window.close()
        self.sync()

    def disconnected(self):
        self.active=False
        if self.owned_window is not None: self.owned_window.removeEventFilter(self)
        self.owned_window=None
        self.sync(False)

    def sync(self, connected=None):
        if self.busy: return
        if self.active and not self.engine.is_running: self.stop(); return
        if connected is None: connected=self.root.com_port_controller.model.is_connected()
        pair=self.pair(); valid=self.valid(pair) if self.protocol else False
        self.root.main_window.set_preset_mode(pair is not None)
        self.view.set_state(self.active,self.engine.user_paused,bool(connected and valid and not self.engine.is_running))
        if not self.active:
            reason = ('Подключите COM-порт' if not connected else
                      'Выберите предустановку' if not pair else
                      'Связанный шаблон отсутствует' if not valid else
                      'Остановите самостоятельный автоопрос' if self.engine.is_running else
                      'Запустить предустановку')
            self.view.start.setToolTip(reason)
            self.view.setToolTip(reason)
        if self.engine.is_running and not self.active:
            for w in (self.view.combo,self.view.new,self.view.edit): w.setEnabled(False)
        self.display.view.setEnabled(not self.active)
        self.view.status.setText(('Автоопрос: '+pair['auto_polling']+'  |  Отображение: '+pair['display']+('' if valid else '  |  Шаблон отсутствует')) if pair else 'Ручной выбор автоопроса и отображения')
