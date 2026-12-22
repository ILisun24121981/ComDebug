# === ФАЙЛ: main.py (ЦЕЛИКОМ) ===
import os
import sys
import pathlib
import traceback
import faulthandler
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication
from app.models.managers.ConfigManager import ConfigManager
from app.models.AtomicJson import atomic_write_json
from app.views.MainWindow import MainWindow
from app.controllers.ApplicationController import ApplicationController
from app.views.AppStyle import AppProxyStyle


def get_base_dir() -> pathlib.Path:
    """Возвращает директорию рядом с .exe после сборки или корень проекта при отладке."""
    if getattr(sys, 'frozen', False):
        return pathlib.Path(sys.executable).resolve().parent
    return pathlib.Path(".").resolve()


# Защита потоков вывода при сборке с флагом --windowed (когда консоли нет)
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# Включаем низкоуровневый дамп стека при C++ сбоях
if getattr(sys, 'frozen', False):
    _crash_log_file = open(get_base_dir() / "crash.log", "a", encoding="utf-8")
    faulthandler.enable(file=_crash_log_file)
else:
    faulthandler.enable()


def global_exception_hook(exc_type, exc_value, exc_tb):
    error_lines = [
        "\n" + "=" * 60,
        "[CRITICAL PYTHON EXCEPTION IN QT SLOT]",
        "".join(traceback.format_exception(exc_type, exc_value, exc_tb)).rstrip(),
        "=" * 60 + "\n"
    ]
    full_msg = "\n".join(error_lines)

    print(full_msg, file=sys.stderr, flush=True)

    # В собранном .exe дополнительно пишем неперехваченные ошибки в crash.log рядом с программой
    if getattr(sys, 'frozen', False):
        try:
            with open(get_base_dir() / "crash.log", "a", encoding="utf-8") as f:
                f.write(full_msg + "\n")
        except Exception:
            pass

    sys.__excepthook__(exc_type, exc_value, exc_tb)


sys.excepthook = global_exception_hook


def ensure_config_environment():
    """Гарантирует физическое наличие структуры папок конфигураций строго рядом с приложением."""
    cfg_dir = get_base_dir() / "Config"
    cfg_dir.mkdir(exist_ok=True)

    # Минимальный шаблон для настроек портов, если файла нет на диске
    port_file = cfg_dir / "port_settings.json"
    if not port_file.exists():
        atomic_write_json(port_file, {"protocols": {}})


def main():
    # Проверяем рабочую среду конфигураций JSON перед стартом
    ensure_config_environment()

    # Инициализация системного движка PyQt6
    app = QApplication(sys.argv)

    # 1. Инициализируем центральную модель конфигураций (Model)
    config_manager = ConfigManager()
    app.setStyle(AppProxyStyle())

    # 2. Инициализируем главное окно (View Container)
    main_window = MainWindow()

    # 3. Запускаем корневой оркестратор, передавая ему Модель и Вид
    root_controller = ApplicationController(
        config_manager=config_manager,
        main_window=main_window
    )

    # При закрытии главного окна закрываем и уничтожаем независимое окно монитора и завершаем процесс
    orig_close_event = main_window.closeEvent

    def _on_main_window_close(event):
        dialog = getattr(
            root_controller.set_cmd_data_view_controller,
            "live_display_dialog",
            None
        )
        if dialog is not None:
            try:
                dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
                dialog.close()
            except RuntimeError:
                pass
            root_controller.set_cmd_data_view_controller.live_display_dialog = None

        orig_close_event(event)
        if event.isAccepted():
            app.quit()

    main_window.closeEvent = _on_main_window_close

    # Отображаем главное окно оператора КНБК на экране
    main_window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
