# === ФАЙЛ: app/models/managers/base/BaseJsonPatternsManager.py (ЦЕЛИКОМ) ===
import json
import os
import pathlib
import re
import subprocess
import sys
from PyQt6.QtWidgets import QApplication, QMessageBox


class BaseJsonPatternsManager:
    """
    Базовый менеджер JSON-конфигураций по протоколам (MVC Model).
    Предоставляет общие утилиты определения корня приложения, естественной сортировки,
    генерации имён TempX и уведомления об ошибках синтаксиса JSON.
    """

    def __init__(self):
        self.base_dir = self.resolve_base_dir()
        self._reported_errors: set[str] = set()

    @staticmethod
    def resolve_base_dir() -> pathlib.Path:
        """Возвращает корневую директорию рядом с .exe или корень проекта при разработке."""
        if getattr(sys, "frozen", False):
            return pathlib.Path(sys.executable).resolve().parent
        # Файл лежит в app/models/managers/base/BaseJsonPatternsManager.py -> parents[4] = корень проекта
        return pathlib.Path(__file__).resolve().parents[4]

    @staticmethod
    def natural_sort_key(text: str):
        """Ключ для естественной алфавитной сортировки (Temp2 перед Temp10)."""
        return [
            int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", text)
        ]

    @staticmethod
    def compute_next_numbered_name(existing_names: list[str], prefix: str = "Temp") -> str:
        """Вычисляет следующее свободное имя вида '<prefix>1', '<prefix>2', ..."""
        if not existing_names:
            return f"{prefix}1"

        max_num = 0
        pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
        for name in existing_names:
            match = pattern.match(str(name).strip())
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num

        return f"{prefix}1" if max_num == 0 else f"{prefix}{max_num + 1}"

    @staticmethod
    def open_file_in_editor(file_path: pathlib.Path):
        """Открывает JSON-файл в программе по умолчанию в ОС."""
        normalized_path = os.path.abspath(str(file_path))
        if os.name == "nt":
            os.startfile(normalized_path)
        else:
            subprocess.Popen(["xdg-open", normalized_path])

    def notify_json_syntax_error(
        self,
        file_path: pathlib.Path,
        err: Exception,
        hint_text: str = "Проверьте наличие лишних запятых, кавычек или незакрытых скобок."
    ):
        """Показывает диалоговое окно с точным указанием файла, строки и кнопкой 'Открыть'."""
        err_key = f"{file_path.resolve()}::{err}"
        if err_key in self._reported_errors:
            return
        self._reported_errors.add(err_key)

        try:
            rel_path = file_path.relative_to(self.base_dir)
        except ValueError:
            rel_path = file_path

        if isinstance(err, json.JSONDecodeError):
            details = (
                f"Файл: {rel_path}\n"
                f"Строка: {err.lineno}, столбец: {err.colno}\n"
                f"Причина: {err.msg}\n\n"
                f"{hint_text}"
            )
        else:
            details = f"Файл: {rel_path}\nОшибка чтения: {err}"

        print(f"[{self.__class__.__name__}] Ошибка синтаксиса JSON:\n{details}")

        app = QApplication.instance()
        if app is not None:
            parent_win = app.activeWindow()
            msg_box = QMessageBox(parent_win)
            msg_box.setIcon(QMessageBox.Icon.Critical)
            msg_box.setWindowTitle("Ошибка синтаксиса JSON")
            msg_box.setText(details)

            btn_open = msg_box.addButton("Открыть", QMessageBox.ButtonRole.ActionRole)
            msg_box.addButton("ОК", QMessageBox.ButtonRole.AcceptRole)
            msg_box.exec()

            if msg_box.clickedButton() == btn_open:
                self.open_file_in_editor(file_path)
