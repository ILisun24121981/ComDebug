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

    def set_paused_for_manual(self, paused: bool):
        """Приостанавливает или возобновляет шаг автоопроса на время ручной команды."""
        if not self.is_running:
            self.is_paused_for_manual = False
            return
        self.is_paused_for_manual = bool(paused)
        if not self.is_paused_for_manual:
            self.schedule_next_step()

    def _execute_current_step(self):
        if not self.is_running or self.is_paused_for_manual or not self.execution_queue:
            return
        cmd_meta = self.execution_queue[self.current_index]

        self.last_dispatched_command_name = cmd_meta["name"]
        print(f"[TRACE-AutoPolling] Фиксация отправляемой команды: '{self.last_dispatched_command_name}'")

        self.send_command_signal.emit(cmd_meta["name"])

    def schedule_next_step(self):
        if not self.is_running or self.is_paused_for_manual or not self.execution_queue:
            return

        cmd_meta = self.execution_queue[self.current_index]
        next_delay = self.model.global_interval_ms
        mode = self.model.current_mode

        if mode == "fixed":
            next_delay = self.model.global_interval_ms
            self.current_index = (self.current_index + 1) % len(
                self.execution_queue
            )
        elif mode == "custom":
            next_delay = cmd_meta["interval_ms"]
            self.current_index = (self.current_index + 1) % len(
                self.execution_queue
            )
        elif mode == "chain":
            if self.current_index < len(self.execution_queue) - 1:
                next_delay = 100
                self.current_index += 1
            else:
                next_delay = self.model.chain_delay_ms
                self.current_index = 0

        self._step_timer.start(max(10, next_delay))

    def handle_stop_execution(self):
        """Вызывается при остановке или обрыве связи."""
        if not self.is_running:
            return
        self.is_running = False
        self.is_paused_for_manual = False
        if self.main_controller and hasattr(self.main_controller, "on_auto_polling_stopped"):
            self.main_controller.on_auto_polling_stopped()
        self.view.set_auto_polling_panel_running_state(False)
        print("[AutoPolling] Фоновый опрос КНБК остановлен.")
