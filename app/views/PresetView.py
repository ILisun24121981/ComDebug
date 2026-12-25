from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QRadioButton, QComboBox, QPushButton, QToolButton
from PyQt6.QtCore import QSize
from app.views.AppStyle import INDUSTRIAL_PANEL_STYLE, CONTROL_HEIGHT, polling_button_style
from app.views.PortLoggerView import _toolbar_icon

class PresetView(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('industrialPanel')
        self.setStyleSheet(INDUSTRIAL_PANEL_STYLE)
        grid = QGridLayout(self)
        grid.setContentsMargins(12,12,12,12)
        grid.setSpacing(8)
        title = QLabel('Предустановка:')
        title.setStyleSheet('font-weight: bold;')
        self.saved = QRadioButton('Сохранённая'); self.new = QRadioButton('Новая')
        self.saved.setChecked(True)
        self.combo = QComboBox(); self.edit = QPushButton('Редактировать')
        self.start = QToolButton(); self.stop = QToolButton()
        for b in (self.start,self.stop):
            b.setFixedSize(CONTROL_HEIGHT, CONTROL_HEIGHT); b.setIconSize(QSize(20,20))
        for b in (self.combo,self.edit): b.setFixedHeight(CONTROL_HEIGHT)
        grid.addWidget(title,0,0); grid.addWidget(self.saved,0,1); grid.addWidget(self.new,0,2)
        grid.addWidget(self.combo,1,0,1,3); grid.addWidget(self.start,1,3); grid.addWidget(self.stop,1,4); grid.addWidget(self.edit,1,5)
        grid.setColumnStretch(0,1)
        self.status = QLabel(); grid.addWidget(self.status,2,0,1,6)
        self.stop.setIcon(_toolbar_icon('stop','#a63232')); self.stop.setToolTip('Остановить предустановку')
        self.stop.setStyleSheet(polling_button_style('#f5e4e4','#a63232','#ecd0d0'))
        self.set_state(False,False,False)

    def set_state(self, running, paused, ready):
        pause = running and not paused
        self.start.setIcon(_toolbar_icon('pause' if pause else 'play','#94601b' if pause else '#22643d'))
        self.start.setStyleSheet(polling_button_style('#f4ebd8','#94601b','#eddfbf') if pause else polling_button_style('#e5f0e8','#22643d','#d2e6d8'))
        self.start.setToolTip('Пауза' if pause else 'Продолжить' if running else 'Запустить предустановку')
        self.start.setEnabled(running or ready); self.stop.setEnabled(running)
        for w in (self.combo,self.saved,self.new,self.edit): w.setEnabled(not running)
