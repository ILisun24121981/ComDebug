# === ФАЙЛ: app/models/AutoPollingPatternsManager.py (ЦЕЛИКОМ) ===
import sys
import json
import pathlib
import re


class AutoPollingPatternsManager:
    """
    Модель управления сохраненными конфигурациями автоопроса (MVC Model).
    Изолированно работает с файлами {Protocol}AutoPollingPatterns.json.
    """

    def __init__(self):
        if getattr(sys, 'frozen', False):
            base_dir = pathlib.Path(sys.executable).resolve().parent
        else:
            base_dir = pathlib.Path(__file__).resolve().parents[3]
        self.config_dir = base_dir / "Config"
        self.config_dir.mkdir(exist_ok=True)

    def _get_file_path(self, protocol_name: str) -> pathlib.Path:
        return self.config_dir / f"{protocol_name}AutoPollingPatterns.json"

    def load_pattern_names(self, protocol_name: str) -> list[str]:
        """Возвращает список названий сохраненных конфигураций опроса."""
        data = self._read_file(protocol_name)
        return list(data.keys())

    def load_pattern_config(self, protocol_name: str, name: str) -> dict:
        """Вычитывает конкретную конфигурацию автоопроса по имени."""
        data = self._read_file(protocol_name)
        return data.get(name, {})

    @staticmethod
    def _natural_sort_key(text: str):
        """Ключ для естественной алфавитной сортировки (Temp2 перед Temp10)."""
        return [
            int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", text)
        ]

    def _sort_patterns_dict(self, data: dict) -> dict:
        """Сортирует шаблоны по алфавиту, сохраняя DefaultPattern в начале файла."""
        sorted_dict = {}
        if "DefaultPattern" in data:
            sorted_dict["DefaultPattern"] = data["DefaultPattern"]

        pattern_keys = [k for k in data.keys() if k != "DefaultPattern"]
        for key in sorted(pattern_keys, key=self._natural_sort_key):
            sorted_dict[key] = data[key]

        return sorted_dict

    def save_pattern(self, protocol_name: str, name: str, config: dict) -> bool:
        """Записывает конфигурацию автоопроса на диск с алфавитной сортировкой."""
        if not protocol_name or not name:
            return False
        data = self._read_file(protocol_name)
        data[name] = config
        return self._write_file(protocol_name, self._sort_patterns_dict(data))

    def delete_patterns(self, protocol_name: str, names: list[str]) -> bool:
        """Удаляет выбранные конфигурации автоопроса и пересортировывает файл."""
        if not protocol_name or not names:
            return False
        data = self._read_file(protocol_name)
        for name in names:
            if name in data:
                del data[name]
        return self._write_file(protocol_name, self._sort_patterns_dict(data))

    def generate_next_default_name(self, protocol_name: str) -> str:
        """
        Сканирует сохраненные имена конфигураций автоопроса.
        ИСПРАВЛЕНО: Если они пусты или шаблонов Temp еще нет —
        всегда возвращает Temp1 в качестве стартового дефолта.
        """
        names = self.load_pattern_names(protocol_name)
        if not names:
            return "Temp1"

        max_num = 0
        pattern = re.compile(r"^Temp(\d+)$", re.IGNORECASE)

        for name in names:
            match = pattern.match(name.strip())
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num

        # Если шаблоны на диске есть, но ни один не подходит под TempX,
        # или максимальный найденный индекс равен 0 — выдаем Temp1
        if max_num == 0:
            return "Temp1"

        return f"Temp{max_num + 1}"

    def _read_file(self, protocol_name: str) -> dict:
        if not protocol_name:
            return {}
        file_path = self._get_file_path(protocol_name)
        if not file_path.exists():
            return {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _write_file(self, protocol_name: str, data: dict) -> bool:
        file_path = self._get_file_path(protocol_name)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False
