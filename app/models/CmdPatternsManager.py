# === ФАЙЛ: app/models/CmdPatternsManager.py (ЦЕЛИКОМ) ===
import sys
import json
import pathlib
import re


class CmdPatternsManager:
    """
    Модель управления шаблонами команд (MVC Model).
    Инкапсулирует чтение, сохранение и бинарный разбор кадров.
    """

    def __init__(self):
        if getattr(sys, 'frozen', False):
            base_dir = pathlib.Path(sys.executable).resolve().parent
        else:
            base_dir = pathlib.Path(".").resolve()

        self.config_dir = base_dir / "Config"
        self.config_dir.mkdir(exist_ok=True)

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

        file_name = f"{protocol_name}CmdPatterns.json"
        file_path = self.config_dir / file_name

        patterns = self._read_file(protocol_name)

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
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка сохранения адресов: {e}")

    def extract_pattern_data(
        self, protocol_name: str, pattern_name: str
    ) -> dict:
        patterns = self._read_file(protocol_name)
        hex_string = patterns.get(pattern_name, "").replace(" ", "")

        result = {
            "dst_addr": 0x00, "src_addr": 0x00,
            "cmd_code": 0x00, "payload_bytes": b""
        }

        if not hex_string or pattern_name == "__service_address__":
            return result

        try:
            full_frame_bytes = bytes.fromhex(hex_string)
            if len(full_frame_bytes) < 5:
                return result

            result["dst_addr"] = int(full_frame_bytes[0])
            result["src_addr"] = int(full_frame_bytes[1])

            if protocol_name == "IDS":
                # HEAD: DST(1) + SRC(1) + LEN(2) + CMD(1) | TAIL: CRC(1)
                if len(full_frame_bytes) >= 6:
                    result["cmd_code"] = int(full_frame_bytes[4])
                    result["payload_bytes"] = full_frame_bytes[5:-1]
            elif protocol_name == "Aps":
                # HEAD: DST(1) + SRC(1) + LEN(2) + CMD(1) | TAIL: CRC(2)
                if len(full_frame_bytes) >= 7:
                    result["cmd_code"] = int(full_frame_bytes[4])
                    result["payload_bytes"] = full_frame_bytes[5:-2]
            elif protocol_name in ("Gels", "Uni"):
                # HEAD: DST(1) + SRC(1) + CMD(1) + LEN(2) | TAIL: CRC(1) + END(1)
                if len(full_frame_bytes) >= 7:
                    result["cmd_code"] = int(full_frame_bytes[2])
                    result["payload_bytes"] = full_frame_bytes[5:-2]
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка разбора кадра ({protocol_name}): {e}")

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
        if not protocol_name:
            protocol_name = "Unknown"

        file_name = f"{protocol_name}CmdPatterns.json"
        file_path = self.config_dir / file_name

        patterns = self._read_file(protocol_name)
        patterns[pattern_name] = raw_packet.hex(" ").upper()
        sorted_patterns = self._sort_patterns_dict(patterns)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(sorted_patterns, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка записи в {file_name}: {e}")
            return False

    def delete_patterns(
        self, protocol_name: str, patterns_to_delete: list[str]
    ) -> bool:
        if not protocol_name or not patterns_to_delete:
            return False

        file_name = f"{protocol_name}CmdPatterns.json"
        file_path = self.config_dir / file_name

        patterns = self._read_file(protocol_name)
        for name in patterns_to_delete:
            if name in patterns:
                del patterns[name]
        sorted_patterns = self._sort_patterns_dict(patterns)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(sorted_patterns, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[CmdPatternsManager] Ошибка при удалении: {e}")
            return False

    def generate_next_default_cmd_name(self, protocol_name: str) -> str:
        """
        ИСПРАВЛЕНО: Сканирует сохраненные шаблоны команд в файле
        {Protocol}CmdPatterns.json и вычисляет следующее имя TempX.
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

    def _read_file(self, protocol_name: str) -> dict:
        if not protocol_name:
            return {}
        file_name = f"{protocol_name}CmdPatterns.json"
        file_path = self.config_dir / file_name

        if not file_path.exists():
            return {}

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
