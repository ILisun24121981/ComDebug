# === ФАЙЛ: app/models/CmdPatternsManager.py (ЧАСТЬ 1 ИЗ 2) ===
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
        """Выбирает названия команд, игнорируя служебную секцию."""
        patterns = self._read_file(protocol_name)
        return [n for n in patterns.keys() if n != "__service_address__"]

    def load_service_addresses(self, protocol_name: str) -> dict:
        """
        Вычитывает сервисные адреса из секции '__service_address__'.
        Для Gels используются теги 'devAddr' и 'modAddr', для остальных — 'destAddr' и 'srcAddr'.
        """
        patterns = self._read_file(protocol_name)
        service_data = patterns.get("__service_address__", {})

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
        Сохраняет сервисные адреса в начало JSON-файла под протокольно-зависимыми ключами.
        """
        if not protocol_name:
            return

        file_path = self._get_file_path(protocol_name)
        patterns = dict(self._read_file(protocol_name))

        if protocol_name == "Gels":
            service_block = {
                "devAddr": dst_hex.upper(),
                "modAddr": src_hex.upper()
            }
        else:
            service_block = {
                "destAddr": dst_hex.upper(),
                "srcAddr": src_hex.upper()
            }

        ordered = {"__service_address__": service_block}
        for k, v in patterns.items():
            if k != "__service_address__":
                ordered[k] = v

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(ordered, f, ensure_ascii=False, indent=2)
            self._patterns_cache[protocol_name] = ordered
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка сохранения адресов: {e}")
# === ФАЙЛ: app/models/managers/CmdPatternsManager.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
    def extract_pattern_data(
        self, protocol_name: str, pattern_name: str
    ) -> dict:
        cache_key = (protocol_name, pattern_name)
        if cache_key in self._extracted_cache:
            return self._extracted_cache[cache_key]

        patterns = self._read_file(protocol_name)
        hex_string = patterns.get(pattern_name, "").replace(" ", "")

        result = {
            "dst_addr": 0x00, "src_addr": 0x00,
            "cmd_code": 0x00, "payload_bytes": b""
        }

        if not hex_string or pattern_name == "__service_address__":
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
        Возвращает новый словарь, где служебный блок '__service_address__' идет первым,
        а остальные команды отсортированы по алфавиту.
        """
        sorted_dict = {}
        if "__service_address__" in patterns:
            sorted_dict["__service_address__"] = patterns["__service_address__"]

        command_keys = [k for k in patterns.keys() if k != "__service_address__"]
        for key in sorted(command_keys, key=self._natural_sort_key):
            sorted_dict[key] = patterns[key]

        return sorted_dict

    def save_pattern(
        self, protocol_name: str, pattern_name: str, raw_packet: bytes
    ) -> bool:
        file_path = self._get_file_path(protocol_name)
        patterns = dict(self._read_file(protocol_name))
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