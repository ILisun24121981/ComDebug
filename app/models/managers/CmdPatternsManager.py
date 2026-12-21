# === ФАЙЛ: app/models/managers/CmdPatternsManager.py (ЧАСТЬ 1 ИЗ 2) ===
import sys
import json
import pathlib
import re
from PyQt6.QtWidgets import QApplication, QMessageBox


class CmdPatternsManager:
    """
    Модель управления шаблонами команд (MVC Model).
    Кеширует прочитанные шаблоны в оперативной памяти и сообщает об ошибках синтаксиса JSON.
    """

    DEFAULT_PATTERN_KEY = "DefaultPattern"
    DEFAULT_ADDRESS_KEY = "DefaultAddress"

    def __init__(self):
        if getattr(sys, 'frozen', False):
            base_dir = pathlib.Path(sys.executable).resolve().parent
        else:
            base_dir = pathlib.Path(__file__).resolve().parents[3]
        self.config_dir = base_dir / "Config"
        self.config_dir.mkdir(exist_ok=True)

        self._patterns_cache: dict[str, dict] = {}
        self._extracted_cache: dict[tuple[str, str], dict] = {}
        self._reported_errors: set[str] = set()

    @classmethod
    def _is_reserved_key(cls, key: str) -> bool:
        return key in (cls.DEFAULT_ADDRESS_KEY, cls.DEFAULT_PATTERN_KEY)

    def invalidate_cache(self, protocol_name: str = None):
        """Сбрасывает кеш шаблонов команд в оперативной памяти и список показанных ошибок."""
        if protocol_name:
            self._patterns_cache.pop(protocol_name, None)
            keys_to_del = [k for k in self._extracted_cache if k[0] == protocol_name]
            for k in keys_to_del:
                self._extracted_cache.pop(k, None)
        else:
            self._patterns_cache.clear()
            self._extracted_cache.clear()
        self._reported_errors.clear()

    def _notify_json_syntax_error(self, file_path: pathlib.Path, err: Exception):
        """Показывает окно с указанием файла шаблонов команд, строки и кнопкой 'Открыть'."""
        err_key = f"{file_path.resolve()}::{err}"
        if err_key in self._reported_errors:
            return
        self._reported_errors.add(err_key)

        try:
            rel_path = file_path.relative_to(self.config_dir.parent)
        except ValueError:
            rel_path = file_path

        if isinstance(err, json.JSONDecodeError):
            details = (
                f"Файл: {rel_path}\n"
                f"Строка: {err.lineno}, столбец: {err.colno}\n"
                f"Причина: {err.msg}\n\n"
                f"Проверьте наличие лишних запятых, кавычек или незакрытых скобок."
            )
        else:
            details = f"Файл: {rel_path}\nОшибка чтения: {err}"

        print(f"[CmdPatternsManager] Ошибка синтаксиса JSON:\n{details}")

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
                self._open_file_in_editor(file_path)

    @staticmethod
    def _open_file_in_editor(file_path: pathlib.Path):
        """Открывает JSON-файл в программе по умолчанию в ОС."""
        import os
        import subprocess
        normalized_path = os.path.abspath(str(file_path))
        if os.name == 'nt':
            os.startfile(normalized_path)
        else:
            subprocess.Popen(['xdg-open', normalized_path])

    def _get_file_path(self, protocol_name: str) -> pathlib.Path:
        """Возвращает полный путь к JSON-файлу шаблонов команд для указанного протокола."""
        if not protocol_name:
            protocol_name = "Unknown"
        return self.config_dir / f"{protocol_name}CmdPatterns.json"

    def load_patterns_names(self, protocol_name: str) -> list[str]:
        """Выбирает названия команд, игнорируя служебные ключи."""
        patterns = self._read_file(protocol_name)
        return [n for n in patterns.keys() if not self._is_reserved_key(n)]

    def get_default_pattern(self, protocol_name: str) -> str:
        """Возвращает имя последнего отправленного шаблона команды (DefaultPattern)."""
        patterns = self._read_file(protocol_name)
        if not isinstance(patterns, dict):
            return ""
        val = patterns.get(self.DEFAULT_PATTERN_KEY, "")
        return str(val).strip() if isinstance(val, str) else ""

    def save_default_pattern(self, protocol_name: str, pattern_name: str) -> bool:
        """Сохраняет имя последней отправленной команды в ключ DefaultPattern."""
        if not protocol_name or not pattern_name or self._is_reserved_key(pattern_name):
            return False

        patterns = dict(self._read_file(protocol_name))
        if pattern_name not in patterns:
            return False
        if patterns.get(self.DEFAULT_PATTERN_KEY) == pattern_name:
            return True

        patterns[self.DEFAULT_PATTERN_KEY] = pattern_name
        sorted_patterns = self._sort_patterns_dict(patterns)
        file_path = self._get_file_path(protocol_name)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(sorted_patterns, f, ensure_ascii=False, indent=2)
            self._patterns_cache[protocol_name] = sorted_patterns
            return True
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка сохранения DefaultPattern: {e}")
            return False

    @staticmethod
    def _build_address_block(protocol_name: str, dst_hex: str, src_hex: str) -> dict:
        if protocol_name == "Gels":
            return {
                "devAddr": dst_hex.upper(),
                "modAddr": src_hex.upper()
            }
        return {
            "destAddr": dst_hex.upper(),
            "srcAddr": src_hex.upper()
        }

    def load_service_addresses(self, protocol_name: str) -> dict:
        """
        Вычитывает адреса по умолчанию из секции 'DefaultAddress'.
        Для Gels используются теги 'devAddr' и 'modAddr', для остальных — 'destAddr' и 'srcAddr'.
        """
        patterns = self._read_file(protocol_name)
        service_data = patterns.get(self.DEFAULT_ADDRESS_KEY, {})

        if protocol_name == "Gels":
            if service_data:
                return {
                    "dst": service_data.get("devAddr", service_data.get("dst", "CA")),
                    "src": service_data.get("modAddr", service_data.get("src", "17"))
                }
            return {"dst": "CA", "src": "17"}
        else:
            if service_data:
                return {
                    "dst": service_data.get("destAddr", service_data.get("dst", "8A")),
                    "src": service_data.get("srcAddr", service_data.get("src", "0A"))
                }
            return {"dst": "8A", "src": "0A"}

    def save_service_addresses(
        self, protocol_name: str, dst_hex: str, src_hex: str
    ):
        """
        Сохраняет адреса по умолчанию в начало JSON-файла в ключ 'DefaultAddress'.
        """
        if not protocol_name:
            return

        file_path = self._get_file_path(protocol_name)
        patterns = dict(self._read_file(protocol_name))
        patterns[self.DEFAULT_ADDRESS_KEY] = self._build_address_block(protocol_name, dst_hex, src_hex)
        ordered = self._sort_patterns_dict(patterns)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(ordered, f, ensure_ascii=False, indent=2)
            self._patterns_cache[protocol_name] = ordered
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка сохранения DefaultAddress: {e}")

# === ФАЙЛ: app/models/managers/CmdPatternsManager.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
    def extract_pattern_data(
        self, protocol_name: str, pattern_name: str
    ) -> dict:
        cache_key = (protocol_name, pattern_name)
        if cache_key in self._extracted_cache:
            return self._extracted_cache[cache_key]

        patterns = self._read_file(protocol_name)
        raw_val = patterns.get(pattern_name, "")
        hex_string = raw_val.replace(" ", "") if isinstance(raw_val, str) else ""

        result = {
            "dst_addr": 0x00, "src_addr": 0x00,
            "cmd_code": 0x00, "payload_bytes": b""
        }

        if not hex_string or self._is_reserved_key(pattern_name):
            self._extracted_cache[cache_key] = result
            return result

        try:
            full_frame_bytes = bytes.fromhex(hex_string)
            if len(full_frame_bytes) < 5:
                self._extracted_cache[cache_key] = result
                return result

            result["dst_addr"] = int(full_frame_bytes[0])
            result["src_addr"] = int(full_frame_bytes[1])

            if protocol_name == "IDS":
                if len(full_frame_bytes) >= 6:
                    result["cmd_code"] = int(full_frame_bytes[4])
                    result["payload_bytes"] = full_frame_bytes[5:-1]
            elif protocol_name == "Aps":
                if len(full_frame_bytes) >= 7:
                    result["cmd_code"] = int(full_frame_bytes[4])
                    result["payload_bytes"] = full_frame_bytes[5:-2]
            elif protocol_name in ("Gels", "Uni"):
                if len(full_frame_bytes) >= 7:
                    result["cmd_code"] = int(full_frame_bytes[2])
                    result["payload_bytes"] = full_frame_bytes[5:-2]
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка разбора кадра ({protocol_name}): {e}")

        self._extracted_cache[cache_key] = result
        return result

    @staticmethod
    def _natural_sort_key(text: str):
        """Ключ для естественной алфавитной сортировки (учитывает регистр и числа внутри строк)."""
        return [
            int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", text)
        ]

    def _sort_patterns_dict(self, patterns: dict) -> dict:
        """
        Возвращает новый словарь, где служебные блоки 'DefaultAddress' и 'DefaultPattern'
        идут первыми, а остальные команды отсортированы по алфавиту.
        """
        sorted_dict = {}
        if self.DEFAULT_ADDRESS_KEY in patterns:
            sorted_dict[self.DEFAULT_ADDRESS_KEY] = patterns[self.DEFAULT_ADDRESS_KEY]

        default_val = patterns.get(self.DEFAULT_PATTERN_KEY)
        if default_val and default_val in patterns and not self._is_reserved_key(default_val):
            sorted_dict[self.DEFAULT_PATTERN_KEY] = default_val

        command_keys = [k for k in patterns.keys() if not self._is_reserved_key(k)]
        for key in sorted(command_keys, key=self._natural_sort_key):
            sorted_dict[key] = patterns[key]

        return sorted_dict

    def save_pattern(
        self, protocol_name: str, pattern_name: str, raw_packet: bytes
    ) -> bool:
        if not protocol_name or not pattern_name or self._is_reserved_key(pattern_name):
            return False

        file_path = self._get_file_path(protocol_name)
        patterns = dict(self._read_file(protocol_name))

        # Перезаписываем DefaultAddress адресами из создаваемого шаблона команды
        if len(raw_packet) >= 2:
            dst_hex = f"{raw_packet[0]:02X}"
            src_hex = f"{raw_packet[1]:02X}"
            patterns[self.DEFAULT_ADDRESS_KEY] = self._build_address_block(protocol_name, dst_hex, src_hex)

        patterns[pattern_name] = raw_packet.hex(" ").upper()
        sorted_patterns = self._sort_patterns_dict(patterns)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(sorted_patterns, f, ensure_ascii=False, indent=2)
            self._patterns_cache[protocol_name] = sorted_patterns
            self._extracted_cache.pop((protocol_name, pattern_name), None)
            return True
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка записи в {file_path.name}: {e}")
            return False

    def delete_patterns(
        self, protocol_name: str, patterns_to_delete: list[str]
    ) -> bool:
        if not protocol_name or not patterns_to_delete:
            return False

        file_path = self._get_file_path(protocol_name)
        patterns = dict(self._read_file(protocol_name))
        for name in patterns_to_delete:
            if name in patterns:
                del patterns[name]
                self._extracted_cache.pop((protocol_name, name), None)
        if patterns.get(self.DEFAULT_PATTERN_KEY) in patterns_to_delete:
            del patterns[self.DEFAULT_PATTERN_KEY]
        sorted_patterns = self._sort_patterns_dict(patterns)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(sorted_patterns, f, ensure_ascii=False, indent=2)
            self._patterns_cache[protocol_name] = sorted_patterns
            return True
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка при удалении: {e}")
            return False

    def generate_next_default_cmd_name(self, protocol_name: str) -> str:
        """
        Сканирует сохраненные шаблоны команд в файле {Protocol}CmdPatterns.json
        и вычисляет следующее имя TempX.
        """
        names = self.load_patterns_names(protocol_name)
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

        if max_num == 0:
            return "Temp1"

        return f"Temp{max_num + 1}"

    def _read_file(self, protocol_name: str, force_reload: bool = False) -> dict:
        if not protocol_name:
            return {}
        if protocol_name in self._patterns_cache and not force_reload:
            return self._patterns_cache[protocol_name]

        file_path = self._get_file_path(protocol_name)
        if not file_path.exists():
            self._patterns_cache[protocol_name] = {}
            return {}

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                self._patterns_cache[protocol_name] = loaded
                return loaded
        except Exception as e:
            self._notify_json_syntax_error(file_path, e)
            return {}
