# === ФАЙЛ: app/models/managers/AutoPollingPatternsManager.py (ЦЕЛИКОМ) ===
import json
from app.models.AtomicJson import atomic_write_json
import pathlib
from app.models.managers.base import BaseJsonPatternsManager


class AutoPollingPatternsManager(BaseJsonPatternsManager):
    """
    Модель управления сохраненными конфигурациями автоопроса (MVC Model).
    Изолированно работает с файлами {Protocol}AutoPollingPatterns.json.
    """

    def __init__(self, error_notifier=None):
        super().__init__(error_notifier=error_notifier)
        self.config_dir = self.base_dir / "Config"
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

    def _sort_patterns_dict(self, data: dict) -> dict:
        """Сортирует шаблоны по алфавиту, сохраняя DefaultPattern в начале файла."""
        sorted_dict = {}
        if "DefaultPattern" in data:
            sorted_dict["DefaultPattern"] = data["DefaultPattern"]

        pattern_keys = [k for k in data.keys() if k != "DefaultPattern"]
        for key in sorted(pattern_keys, key=self.natural_sort_key):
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
        """Вычисляет следующее свободное имя Temp1, Temp2, ..."""
        names = [n for n in self.load_pattern_names(protocol_name) if n != "DefaultPattern"]
        return self.compute_next_numbered_name(names, prefix="Temp")

    def _read_file(self, protocol_name: str) -> dict:
        if not protocol_name:
            return {}
        file_path = self._get_file_path(protocol_name)
        if not file_path.exists():
            return {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            self.notify_json_syntax_error(file_path, e)
            return {}

    def _write_file(self, protocol_name: str, data: dict) -> bool:
        file_path = self._get_file_path(protocol_name)
        try:
            atomic_write_json(file_path, data, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False
