import os
import sys
import json
import pathlib
import xml.etree.ElementTree as ET
from typing import Dict, Any, Optional

class ConfigManager:
    """
    Класс-менеджер для централизованной работы с конфигурациями проекта.
    Изолирует логику чтения JSON и XML от бизнес-моделей приложения.
    """

    def __init__(self):
        if getattr(sys, 'frozen', False):
            self.project_root: pathlib.Path = pathlib.Path(sys.executable).resolve().parent
        else:
            self.project_root: pathlib.Path = pathlib.Path(__file__).resolve().parents[3]

        config_dir = self.project_root / "Config"
        config_dir.mkdir(exist_ok=True)

        self.cmd_json_path: pathlib.Path = config_dir / "cmd.json"
        self.port_json_path: pathlib.Path = config_dir / "port_settings.json"
        self.struct_path: pathlib.Path = config_dir / "struct.xml"
        self.ids_json_path: pathlib.Path = config_dir / "IDS_ID.json"

    @staticmethod
    def _parse_int(value: Any) -> int:
        """Вспомогательный метод для безопасной конвертации HEX-строк или чисел в int."""
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            if value.lower().startswith("0x"):
                return int(value, 16)
            return int(value)
        return 0

    def get_max_packet_size(self) -> int:
        """Вычитывает максимальную длину пакета MaxPacketSize из Config/port_settings.json."""
        if not self.port_json_path.exists():
            return 2048
        try:
            with open(self.port_json_path, "r", encoding="utf-8") as f:
                config_data = json.load(f)
            val = int(config_data.get("MaxPacketSize", 2048))
            return max(16, val)
        except Exception as e:
            print(f"[ConfigManager] Ошибка чтения MaxPacketSize: {e}")
            return 2048

    def get_port_settings(self, protocol_name: str) -> Dict[str, Any]:
        """
        Вычитывает физические настройки связи COM-порта для указанного протокола.
        Данные загружаются из изолированного файла Config/port_settings.json.
        """
        default_settings = {
            "baud_rate": 9600, "bytesize": 8, "parity": "None",
            "stopbits": 1.0, "flow_control": "None",
            "max_packet_size": 2048
        }

        if not self.port_json_path.exists():
            print(f"[ConfigManager] Предупреждение: {self.port_json_path.name} не найден.")
            return default_settings

        try:
            with open(self.port_json_path, "r", encoding="utf-8") as f:
                config_data = json.load(f)

            max_pkt_size = max(16, int(config_data.get("MaxPacketSize", 2048)))
            proto_data = config_data.get("protocols", {}).get(protocol_name, {})
            if not proto_data:
                default_settings["max_packet_size"] = max_pkt_size
                return default_settings

            return {
                "baud_rate": int(proto_data.get("Speed", 9600)),
                "bytesize": int(proto_data.get("DataBits", 8)),
                "parity": proto_data.get("Parity", "None"),
                "stopbits": float(proto_data.get("StopBits", 1.0)),
                "flow_control": proto_data.get("FlowControl", "None"),
                "max_packet_size": max_pkt_size
            }
        except Exception as e:
            print(f"[ConfigManager] Ошибка чтения настроек COM-порта: {e}")

        return default_settings
    def load_commands(self, target_mnem: str, protocol_name: str) -> Dict[str, Any]:
        """
        Загружает адреса, команды и таблицы ResponseMapping для устройства из cmd.json.
        Возвращает структурированный словарь с конфигурацией.
        """
        result = {
            "target_address": 0x00, "sender_address": 0x00,
            "commands": {}, "response_mappings": {}
        }

        if not self.cmd_json_path.exists():
            return result

        try:
            with open(self.cmd_json_path, "r", encoding="utf-8") as f:
                config_data = json.load(f)

            device_data = config_data.get("Device", {})
            if device_data.get("mnemonics") != target_mnem:
                return result

            protocol_data = device_data.get("protocols", {}).get(protocol_name, {})
            if not protocol_data:
                return result

            # Извлекаем адреса в зависимости от выбранного протокола обмена
            if protocol_name == "Gels":
                target_addr_raw = protocol_data.get("DeviceAddress", "0x00")
                sender_addr_raw = protocol_data.get("ModuleAddress", "0x00")
            else:
                target_addr_raw = protocol_data.get("DestinationAddress", "0x00")
                sender_addr_raw = protocol_data.get("SourceAddress", "0x00")

            result["target_address"] = self._parse_int(target_addr_raw)
            result["sender_address"] = self._parse_int(sender_addr_raw)

            # Собираем жесткие команды
            json_commands = protocol_data.get("Commands", {})
            for key, meta in json_commands.items():
                result["commands"][key] = {
                    "value": self._parse_int(meta.get("value")),
                    "struct_id": meta.get("struct_id")
                }

            # Собираем таблицу ResponseMapping (для динамических ответов радиоканала)
            json_mapping = protocol_data.get("ResponseMapping", {})
            for packet_id_str, meta in json_mapping.items():
                packet_id = self._parse_int(packet_id_str)
                result["response_mappings"][packet_id] = meta.get("struct_id")

        except Exception as e:
            print(f"[ConfigManager] Ошибка парсинга команд из JSON: {e}")

        return result

    def load_structures(self, byte_order_marker: str) -> Dict[str, Any]:
        """
        Загружает описание бинарных структур из Config/struct.xml.
        Автоматически компилирует форматные строки для struct.unpack с учетом byte_order.
        """
        import struct
        structures_dict = {}

        if not self.struct_path.exists():
            print(f"[ConfigManager] Ошибка: {self.struct_path.name} отсутствует!")
            return structures_dict

        try:
            tree = ET.parse(str(self.struct_path))
            root = tree.getroot()
            for node in root.findall("Structure"):
                struct_id = node.get("id")
                if not struct_id:
                    continue

                fields = []
                format_parts = [byte_order_marker]  # Первым идет маркер порядка байт (< или >)

                for f_node in node.findall("Field"):
                    fields.append(f_node.get("name"))
                    format_parts.append(f_node.get("type"))

                fmt_string = "".join(format_parts)
                structures_dict[struct_id] = {
                    "format": fmt_string,
                    "fields": fields,
                    "size": struct.calcsize(fmt_string)
                }
        except Exception as e:
            print(f"[ConfigManager] Ошибка разбора struct.xml: {e}")

        return structures_dict

    def load_ids_identifiers(self) -> Dict[int, dict]:
        """
        ИСПРАВЛЕНО: Загружает расширенную карту динамических идентификаторов и их типов для IDS.
        Возвращает словарь вида {int_id: {"name": "...", "type": "..."}}.
        """
        default_ids = {
            0x01: {"name": "INC", "type": "uint16"},
            0x02: {"name": "AZM", "type": "uint16"},
            0x03: {"name": "SHRISK", "type": "3bits"},
            0x04: {"name": "MSHRMS", "type": "uint16"},
            0x05: {"name": "SS", "type": "2bits"},
            0x06: {"name": "CMD", "type": "uint8"},
            0x07: {"name": "GRUP", "type": "uint8"},
            0x08: {"name": "GRR", "type": "uint8"},
            0x09: {"name": "GRD", "type": "uint8"},
            0x0A: {"name": "GRL", "type": "uint8"},
            0x0B: {"name": "GRA", "type": "uint8"},
            0xF0: {"name": "STATUS", "type": "uint32"}
        }

        if not self.ids_json_path.exists():
            print(f"[ConfigManager] Предупреждение: {self.ids_json_path.name} не найден.")
            return default_ids

        try:
            with open(self.ids_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            result = {}
            json_ids = data.get("IDS_Identifiers", {})
            for hex_id_str, meta in json_ids.items():
                int_id = int(hex_id_str, 16) if hex_id_str.lower().startswith("0x") else int(hex_id_str)
                result[int_id] = {
                    "name": meta.get("name", f"ID_{hex_id_str}"),
                    "type": meta.get("type", "uint32")  # Дефолтный фоллбэк на полные 32 бита
                }
            return result
        except Exception as e:
            print(f"[ConfigManager] Ошибка парсинга IDS_ID.json: {e}")
            return default_ids
