from app.views.JsonErrorNotifier import show_json_error
# === ФАЙЛ: app/controllers/AutoPollingController.py (ЦЕЛИКОМ) ===
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from app.views.AutoPollingSettingView import AutoPollingSettingView
from app.models.managers.AutoPollingPatternsManager import AutoPollingPatternsManager


class AutoPollingController(QObject):
    """
    Контроллер автоматического циклического опроса КНБК (MVC Engine).
    Обеспечивает асинхронный автомат шагов и корректную паузу при ручных запросах.
    """
    send_command_signal = pyqtSignal(str)
    state_changed = pyqtSignal()

    def __init__(self, view, model, main_controller=None):
        super().__init__()
        self.view = view  # Ссылка на MainWindow
        self.model = model
        self.main_controller = main_controller
        self.auto_patterns_manager = AutoPollingPatternsManager(error_notifier=show_json_error)

        self.execution_queue = []
        self.current_index = 0
        self.is_running = False
        self.is_paused_for_manual = False

        self.last_dispatched_command_name = ""

        self._step_timer = QTimer(self)
        self._step_timer.setSingleShot(True)
        self._step_timer.timeout.connect(self._execute_current_step)
        self._awaiting_completion = False
        self.user_paused = False

    def execute_polling_configuration_dialog(self) -> bool:
        """Открывает окно настройки и возвращает результат закрытия."""
        try:
            combo = self.view.send_cmd_view.pattern_combobox
            saved_patterns = [combo.itemText(i) for i in range(combo.count())]
        except Exception:
            saved_patterns = []

        current_config = {
            "mode": self.model.current_mode,
            "global_interval_ms": self.model.global_interval_ms,
            "chain_delay_ms": self.model.chain_delay_ms,
            "patterns": self.model.patterns_config
        }

        dialog = AutoPollingSettingView(
            saved_patterns, current_config, parent=self.view
        )

        if dialog.exec() == AutoPollingSettingView.DialogCode.Accepted:
            new_config = dialog.get_user_configuration()
            self.model.update_configuration(
                mode=new_config["mode"],
                global_int=new_config["global_interval_ms"],
                chain_del=new_config["chain_delay_ms"],
                config=new_config["patterns"]
            )
            return True
        return False

    def handle_start_by_ui_context(self, is_saved_mode: bool):
        """Инициирует пуск фоновой сессии опроса и фиксирует адреса автоопроса."""
        if self.is_running:
            return

        self.execution_queue = self.model.get_active_polling_queue()
        if any(not isinstance(s.get("interval_ms"), int) or not 0 <= s["interval_ms"] <= 120000 or not isinstance(s.get("timeout_ms",1500), int) or not 10 <= s.get("timeout_ms",1500) <= 120000 for s in self.execution_queue):
            self.view.send_cmd_view.show_error("Ошибка", "Некорректные интервалы опроса. Откройте настройки.")
            return

        if not self.execution_queue:
            self.view.send_cmd_view.show_error(
                "Предупреждение автоопроса",
                "В конфигурации нет активных команд! Настройте параметры."
            )
            return

        self.is_running = True
        self.is_paused_for_manual = False
        self.current_index = 0
        self.last_dispatched_command_name = ""

        if self.main_controller and hasattr(self.main_controller, "on_auto_polling_started"):
            self.main_controller.on_auto_polling_started(self.execution_queue)

        self.view.set_auto_polling_panel_running_state(True)
        print("[AutoPolling] Фоновый опрос запущен.")
        self._awaiting_completion = False
        self._step_timer.start(10)
        self.state_changed.emit()

    def _resume(self):
        if self.is_running and not self.user_paused and not self.is_paused_for_manual and not self._awaiting_completion:
            self._step_timer.start(10)

    def toggle_pause(self):
        if not self.is_running: return
        self.user_paused = not self.user_paused
        self.view.auto_patterns_view.set_paused(self.user_paused)
        if self.user_paused: self._step_timer.stop()
        else: self._resume()
        self.state_changed.emit()

    def set_paused_for_manual(self, paused):
        if not self.is_running: return
        self.is_paused_for_manual = bool(paused)
        if paused:
            self._step_timer.stop()
            self._awaiting_completion = False
        else: self._resume()

    def _execute_current_step(self):
        if not self.is_running or self.user_paused or self.is_paused_for_manual or self._awaiting_completion: return
        if self.main_controller.transaction_manager.active:
            self._step_timer.start(50)
            return
        cmd = self.execution_queue[self.current_index]
        self.last_dispatched_command_name = cmd['name']
        self._awaiting_completion = True
        self.send_command_signal.emit(cmd['name'])

    def schedule_next_step(self):
        if not self.is_running or not self._awaiting_completion: return
        self._awaiting_completion = False
        cmd = self.execution_queue[self.current_index]
        last = self.current_index == len(self.execution_queue)-1
        delay = cmd['interval_ms']
        if last and self.model.current_mode == 'chain': delay = self.model.chain_delay_ms
        elif last and self.model.current_mode == 'sequence': delay += self.model.chain_delay_ms
        self.current_index = (self.current_index+1) % len(self.execution_queue)
        if not self.user_paused and not self.is_paused_for_manual: self._step_timer.start(max(10,delay))

    def handle_stop_execution(self):
        if not self.is_running: return
        self.is_running = False
        self._step_timer.stop()
        self._awaiting_completion = False
        self.user_paused = False
        self.is_paused_for_manual = False
        self.execution_queue = []
        self.view.auto_patterns_view.set_paused(False)
        if self.main_controller: self.main_controller.on_auto_polling_stopped()
        self.view.set_auto_polling_panel_running_state(False)
        self.state_changed.emit()
