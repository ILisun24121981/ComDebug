# === ФАЙЛ: app/models/managers/CmdViewManager.py (ЧАСТЬ 1 ИЗ 4) ===
import json
import pathlib
import sys
import re
from PyQt6.QtWidgets import QApplication, QMessageBox


class CmdViewManager:
    """
    Модель управления картой соответствий команд, бинарными структурами (Structures/)
    и визуальными представлениями (ViewStructures/).
    Хранит валидные схемы в RAM; при ошибке синтаксиса JSON возвращает None.
    """

    DEFAULT_VIEW_KEY = "DefaultView"

    def __init__(self):
        if getattr(sys, 'frozen', False):
            base_dir = pathlib.Path(sys.executable).resolve().parent
        else:
            base_dir = pathlib.Path(__file__).resolve().parents[3]

        self.mappings_dir = base_dir / "ViewMappings"
        self.mappings_dir.mkdir(exist_ok=True)

        self.structures_dir = base_dir / "Structures"
        self.structures_dir.mkdir(exist_ok=True)

        self.view_structs_dir = base_dir / "ViewStructures"
        self.view_structs_dir.mkdir(exist_ok=True)

        self._structures_cache: dict | None = None
        self._views_cache: dict | None = None
        self._mappings_cache: dict[str, dict] = {}
        self._reported_errors: set[str] = set()

    def invalidate_cache(self):
        """Сбрасывает кеш в оперативной памяти и список показанных ошибок."""
        self._structures_cache = None
        self._views_cache = None
        self._mappings_cache.clear()
        self._reported_errors.clear()

    def _notify_json_syntax_error(self, file_path: pathlib.Path, err: Exception):
        """Показывает диалоговое окно с точным указанием файла, строки и кнопкой 'Открыть'."""
        err_key = f"{file_path.resolve()}::{err}"
        if err_key in self._reported_errors:
            return
        self._reported_errors.add(err_key)

        try:
            rel_path = file_path.relative_to(self.structures_dir.parent)
        except ValueError:
            rel_path = file_path

        if isinstance(err, json.JSONDecodeError):
            details = (
                f"Файл: {rel_path}\n"
                f"Строка: {err.lineno}, столбец: {err.colno}\n"
                f"Причина: {err.msg}\n\n"
                f"Исправьте ошибку в файле и повторно нажмите «Открыть»."
            )
        else:
            details = f"Файл: {rel_path}\nОшибка чтения: {err}"

        print(f"[CmdViewManager] Ошибка синтаксиса JSON:\n{details}")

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
        return self.mappings_dir / f"{protocol_name}CmdViewMappings.json"

    def load_available_binary_structures(self, force_reload: bool = False) -> dict | None:
        """Возвращает описания бинарных протоколов из RAM или None при ошибке синтаксиса JSON."""
        if self._structures_cache is not None and not force_reload:
            return self._structures_cache

        available_structs = {}
        if self.structures_dir.exists():
            for file_path in self.structures_dir.glob("*.json"):
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception as e:
                    self._structures_cache = None
                    self._notify_json_syntax_error(file_path, e)
                    return None

                struct_name = file_path.stem
                raw_colors = data.get("colors") if isinstance(data.get("colors"), dict) else {}
                colors_map = {str(k).strip(): str(v).strip() for k, v in raw_colors.items()}

                if "Blocks" in data or str(data.get("Structure_Type", "")).lower().strip() == "dynamic":
                    available_structs[struct_name] = {
                        "type": "dynamic",
                        "blocks": data.get("Blocks", []),
                        "fields": [],
                        "colors": colors_map
                    }
                else:
                    available_structs[struct_name] = {
                        "type": "static",
                        "size": data.get("Total_Size_Bytes", 0),
                        "fields": data.get("Fields", []),
                        "colors": colors_map
                    }

        self._structures_cache = available_structs
        return available_structs

    def load_available_view_structures(self, force_reload: bool = False) -> dict | None:
        """Возвращает визуальные раскладки из RAM или None при ошибке синтаксиса JSON."""
        if self._views_cache is not None and not force_reload:
            return self._views_cache

        available_views = {}
        if self.view_structs_dir.exists():
            for file_path in self.view_structs_dir.glob("*.json"):
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception as e:
                    self._views_cache = None
                    self._notify_json_syntax_error(file_path, e)
                    return None

                view_name = file_path.stem
                target_struct = str(data.get("Target_Structure", "")).strip() or view_name
                display_view_name = str(data.get("View_Name", "")).strip()
                raw_colors = data.get("colors") if isinstance(data.get("colors"), dict) else {}
                colors_map = {str(k).strip(): str(v).strip() for k, v in raw_colors.items()}

                available_views[view_name] = {
                    "view_name": display_view_name,
                    "target_structure": target_struct,
                    "top_bar": data.get("TopBar", []),
                    "cards": data.get("Cards", []),
                    "colors": colors_map,
                    "raw_data": data
                }

        self._views_cache = available_views
        return available_views

    def load_pattern_names(self, protocol_name: str) -> list[str]:
        """Возвращает список названий сохраненных комплексных конфигураций (без служебного ключа)."""
        data = self._read_file(protocol_name)
        if not data:
            return []
        return [k for k in data.keys() if k != self.DEFAULT_VIEW_KEY]

    def load_pattern_config(self, protocol_name: str, name: str, force_reload: bool = False) -> dict | None:
        """Вычитывает конфигурацию маппингов по имени (возвращает None при ошибке синтаксиса JSON)."""
        if not name or name == self.DEFAULT_VIEW_KEY:
            return {}
        data = self._read_file(protocol_name, force_reload=force_reload)
        if data is None:
            return None
        val = data.get(name, {})
        return val if isinstance(val, dict) else {}

    def get_last_selected_pattern(self, protocol_name: str) -> str:
        """Возвращает имя последнего использованного шаблона отображения (DefaultView)."""
        data = self._read_file(protocol_name)
        if not isinstance(data, dict):
            return ""
        val = data.get(self.DEFAULT_VIEW_KEY, "")
        return str(val).strip() if isinstance(val, str) else ""

    def save_last_selected_pattern(self, protocol_name: str, pattern_name: str) -> bool:
        """Запоминает последний использованный шаблон отображения в ключе DefaultView."""
        if not protocol_name or not pattern_name or pattern_name == self.DEFAULT_VIEW_KEY:
            return False
        existing = self._read_file(protocol_name)
        if existing is None:
            return False
        if existing.get(self.DEFAULT_VIEW_KEY) == pattern_name:
            return True
        data = dict(existing)
        data[self.DEFAULT_VIEW_KEY] = pattern_name
        sorted_data = self._sort_patterns_dict(data)
        if self._write_file(protocol_name, sorted_data):
            self._mappings_cache[protocol_name] = sorted_data
            return True
        return False

    @staticmethod
    def _natural_sort_key(text: str):
        return [
            int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", text)
        ]

    def _sort_patterns_dict(self, data: dict) -> dict:
        sorted_dict = {}
        if self.DEFAULT_VIEW_KEY in data and data[self.DEFAULT_VIEW_KEY]:
            sorted_dict[self.DEFAULT_VIEW_KEY] = data[self.DEFAULT_VIEW_KEY]
        pattern_keys = [k for k in data.keys() if k != self.DEFAULT_VIEW_KEY]
        for key in sorted(pattern_keys, key=self._natural_sort_key):
            sorted_dict[key] = data[key]
        return sorted_dict

    # === ФАЙЛ: app/models/managers/CmdViewManager.py (ЧАСТЬ 2 ИЗ 4) ===
    def save_pattern(self, protocol_name: str, name: str, config: dict) -> bool:
        if not protocol_name or not name or name == self.DEFAULT_VIEW_KEY:
            return False
        existing = self._read_file(protocol_name)
        if existing is None:
            return False
        data = dict(existing)
        data[name] = config
        sorted_data = self._sort_patterns_dict(data)
        if self._write_file(protocol_name, sorted_data):
            self._mappings_cache[protocol_name] = sorted_data
            return True
        return False

    def delete_patterns(self, protocol_name: str, names: list[str]) -> bool:
        if not protocol_name or not names:
            return False
        existing = self._read_file(protocol_name)
        if existing is None:
            return False
        data = dict(existing)
        for name in names:
            if name in data:
                del data[name]
        if data.get(self.DEFAULT_VIEW_KEY) in names:
            del data[self.DEFAULT_VIEW_KEY]
        sorted_data = self._sort_patterns_dict(data)
        if self._write_file(protocol_name, sorted_data):
            self._mappings_cache[protocol_name] = sorted_data
            return True
        return False

    def generate_next_default_name(self, protocol_name: str) -> str:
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

        return "Temp1" if max_num == 0 else f"Temp{max_num + 1}"

    def _read_file(self, protocol_name: str, force_reload: bool = False) -> dict | None:
        if not protocol_name:
            return {}
        if protocol_name in self._mappings_cache and not force_reload:
            return self._mappings_cache[protocol_name]

        file_path = self._get_file_path(protocol_name)
        if not file_path.exists():
            self._mappings_cache[protocol_name] = {}
            return {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                self._mappings_cache[protocol_name] = loaded
                return loaded
        except Exception as e:
            self._mappings_cache.pop(protocol_name, None)
            self._notify_json_syntax_error(file_path, e)
            return None

    def _write_file(self, protocol_name: str, data: dict) -> bool:
        file_path = self._get_file_path(protocol_name)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def _generate_next_name_in_dir(self, target_dir: pathlib.Path, prefix: str = "Temp") -> str:
        if not target_dir.exists():
            return f"{prefix}1"

        max_num = 0
        pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
        for file_path in target_dir.glob("*.json"):
            match = pattern.match(file_path.stem.strip())
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num

        return f"{prefix}1" if max_num == 0 else f"{prefix}{max_num + 1}"

    def generate_next_binary_struct_default_name(self) -> str:
        return self._generate_next_name_in_dir(self.structures_dir, prefix="Struct")

    def generate_next_struct_default_name(self) -> str:
        return self._generate_next_name_in_dir(self.view_structs_dir, prefix="View")

    @staticmethod
    def _reveal_file_in_explorer(file_path: pathlib.Path):
        import os
        import subprocess
        normalized_path = os.path.abspath(str(file_path))
        if os.name == 'nt':
            subprocess.Popen(f'explorer /select,"{normalized_path}"')
        else:
            subprocess.Popen(['xdg-open', os.path.dirname(normalized_path)])

    # === ФАЙЛ: app/models/CmdViewManager.py (ЧАСТЬ 2 ИЗ 4) ===
    def save_pattern(self, protocol_name: str, name: str, config: dict) -> bool:
        if not protocol_name or not name:
            return False
        existing = self._read_file(protocol_name)
        if existing is None:
            return False
        data = dict(existing)
        data[name] = config
        sorted_data = self._sort_patterns_dict(data)
        if self._write_file(protocol_name, sorted_data):
            self._mappings_cache[protocol_name] = sorted_data
            return True
        return False

    def delete_patterns(self, protocol_name: str, names: list[str]) -> bool:
        if not protocol_name or not names:
            return False
        existing = self._read_file(protocol_name)
        if existing is None:
            return False
        data = dict(existing)
        for name in names:
            if name in data:
                del data[name]
        if data.get(self.LAST_SELECTED_KEY) in names:
            del data[self.LAST_SELECTED_KEY]
        sorted_data = self._sort_patterns_dict(data)
        if self._write_file(protocol_name, sorted_data):
            self._mappings_cache[protocol_name] = sorted_data
            return True
        return False

    def generate_next_default_name(self, protocol_name: str) -> str:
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

        return "Temp1" if max_num == 0 else f"Temp{max_num + 1}"

    def _read_file(self, protocol_name: str, force_reload: bool = False) -> dict | None:
        if not protocol_name:
            return {}
        if protocol_name in self._mappings_cache and not force_reload:
            return self._mappings_cache[protocol_name]

        file_path = self._get_file_path(protocol_name)
        if not file_path.exists():
            self._mappings_cache[protocol_name] = {}
            return {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                self._mappings_cache[protocol_name] = loaded
                return loaded
        except Exception as e:
            self._mappings_cache.pop(protocol_name, None)
            self._notify_json_syntax_error(file_path, e)
            return None

    def _write_file(self, protocol_name: str, data: dict) -> bool:
        file_path = self._get_file_path(protocol_name)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def _generate_next_name_in_dir(self, target_dir: pathlib.Path, prefix: str = "Temp") -> str:
        if not target_dir.exists():
            return f"{prefix}1"

        max_num = 0
        pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
        for file_path in target_dir.glob("*.json"):
            match = pattern.match(file_path.stem.strip())
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num

        return f"{prefix}1" if max_num == 0 else f"{prefix}{max_num + 1}"

    def generate_next_binary_struct_default_name(self) -> str:
        return self._generate_next_name_in_dir(self.structures_dir, prefix="Struct")

    def generate_next_struct_default_name(self) -> str:
        return self._generate_next_name_in_dir(self.view_structs_dir, prefix="View")

    @staticmethod
    def _reveal_file_in_explorer(file_path: pathlib.Path):
        import os
        import subprocess
        normalized_path = os.path.abspath(str(file_path))
        if os.name == 'nt':
            subprocess.Popen(f'explorer /select,"{normalized_path}"')
        else:
            subprocess.Popen(['xdg-open', os.path.dirname(normalized_path)])

    # === ФАЙЛ: app/models/managers/CmdViewManager.py (ЧАСТЬ 3 ИЗ 4) ===
    def create_binary_structure_template(self, struct_name: str) -> tuple[bool, str]:
        """Создает файл-заготовку бинарной структуры в папке Structures/ со всеми примерами и инструкцией наверху."""
        if not struct_name:
            return False, "Имя структуры данных пустое"

        bin_path = self.structures_dir / f"{struct_name}.json"
        if bin_path.exists():
            return False, f"Файл структуры данных {struct_name}.json уже существует!"

        binary_template = {
            "//_COMMENT_//": "ОПИСАНИЕ БИНАРНОГО ПРОТОКОЛА (папка Structures/). Содержит ТОЛЬКО байты, типы Си, биты и ветвления (без настроек GUI).",
            "//_STRUCTURES_GUIDE_//": [
                "1. ОБЩИЕ ПРАВИЛА: Имя файла без '.json' — имя структуры ('Target_Structure' / 'ref_struct').",
                "   Порядок байт: Aps -> Big-Endian (>), Gels/Uni -> Little-Endian (<).",
                "2. ДВА ФОРМАТА ФАЙЛА:",
                "   А) Простой пакет фиксированного состава: укажите в корне массив 'Fields': [ ... ] (без 'Blocks').",
                "   Б) Пакет с дискриминаторами и ветвлениями: укажите в корне массив 'Blocks': [ ... ].",
                "3. ТИПЫ СИ И МАССИВЫ: 'uint8_t', 'int8_t', 'uint16_t', 'int16_t', 'uint32_t', 'int32_t', 'uint64_t', 'int64_t', 'float', 'double', '<тип>:<биты>'.",
                "   Массивы задаются через размерность в типе ('uint16_t[16]') или ключ 'count': 16 — разворачиваются в Name[0]..Name[15].",
                "   Опционально у любого поля/бита можно задать 'description': 'Комментарий' (появится значок ⓘ с подсказкой при наведении).",
                "4. БИТОВЫЕ ПОЛЯ: 'bitfields': [{'name': 'Flag', 'offset': 0, 'width': 1, 'description': '...', 'values': {'0': 'Нет', '1': 'Да'}}].",
                "   Если элементу задать 'id', он становится дискриминатором для условных битов внутри 'bitfields' и для блоков 'switch'.",
                "   Если бит-дискриминатор лежит в старших битах (например, offset: 15), опишите его в 'bitfields' первым.",
                "5. ТИПЫ БЛОКОВ В 'Blocks' И НАЛОЖЕНИЕ МАСОК ('overrides'):",
                "   - 'fields': безусловный блок ('id', 'Fields': [...] или 'ref_struct': 'ИмяФайлаИзStructures').",
                "   - 'discriminator': считывает селектор ('id', 'type', опционально 'values' и 'description'). Должен идти РАНЬШЕ, чем 'switch'.",
                "   - 'switch': ветвление по 'discriminator_id' из словаря 'Variants' (ключи в HEX '0x01' или DEC '1').",
                "   - 'repeat_until_end': накладывает шаблон ('Fields' или 'ref_struct') и сдвигает его до конца пакета; остаток неполных байт фиксируется автоматически.",
                "   - 'overrides': накладывает изменения поверх 'ref_struct' (полная замена 'bitfields' или точечная правка 'bitfields_overrides')."
            ],
            "Structure_Name": struct_name,
            "Blocks": [
                {
                    "block_type": "fields",
                    "id": "blk_header",
                    "Fields": [
                        {
                            "name": "Status_Word",
                            "type": "uint32_t",
                            "description": "Слово состояния забойного модуля",
                            "bitfields": [
                                {
                                    "name": "VarDataFlag",
                                    "id": "disc_vardata_flag",
                                    "offset": 15,
                                    "width": 1,
                                    "description": "Флаг выбора формата младшего байта слова состояния",
                                    "values": {"0": "Метод 0", "1": "Метод 1"}
                                },
                                {
                                    "discriminator_id": "disc_vardata_flag",
                                    "Variants": {
                                        "0": [
                                            {"name": "CmdCounter", "offset": 0, "width": 2},
                                            {"name": "CuRpm", "offset": 2, "width": 2}
                                        ],
                                        "1": [
                                            {"name": "LastCmd", "offset": 0, "width": 8}
                                        ]
                                    }
                                },
                                {
                                    "name": "WorkMode",
                                    "offset": 8,
                                    "width": 1,
                                    "description": "Текущий режим работы прибора",
                                    "values": {"0": "Ожидание", "1": "Бурение"}
                                },
                                {"name": "Reserve_Bits", "offset": 28, "width": 4}
                            ]
                        },
                        {"name": "Temp", "type": "int16_t", "description": "Температура платы электроники"},
                        {"name": "Samples", "type": "uint16_t[4]", "description": "Массив из 4 отсчётов АЦП"}
                    ]
                },
                {
                    "block_type": "discriminator",
                    "id": "disc_packet_type",
                    "type": "uint8_t",
                    "values": {
                        "0x00": "Пустой пакет",
                        "0x01": "Встроенные и битовые поля",
                        "0x02": "Ссылка ref_struct без изменений",
                        "0x03": "Ссылка ref_struct с наложением overrides",
                        "0x04": "Пакет с повторяющимися записями до конца"
                    }
                },
                {
                    "block_type": "switch",
                    "id": "sw_payload",
                    "discriminator_id": "disc_packet_type",
                    "Variants": {
                        "0x00": {"Fields": []},
                        "0x01": {
                            "Fields": [
                                {"name": "Voltage", "type": "uint16_t"},
                                {"name": "ErrFlags", "type": "uint8_t:3", "values": {"0": "Ок", "1": "Ошибка"}},
                                {"name": "PadBits", "type": "uint8_t:5"}
                            ]
                        },
                        "0x02": {"ref_struct": "Gamma4"},
                        "0x03": {
                            "ref_struct": "Gamma4",
                            "overrides": {
                                "Gamma1": {
                                    "bitfields": [
                                        {"name": "Sensor_OK", "offset": 0, "width": 1, "values": {"0": "Сбой", "1": "Норма"}},
                                        {"name": "Gain_Mode", "offset": 1, "width": 2, "values": {"0": "x1", "1": "x2", "2": "x4"}}
                                    ]
                                }
                            }
                        },
                        "0x04": {
                            "Fields": [
                                {"name": "RecordSeriesId", "type": "uint16_t"}
                            ]
                        }
                    }
                },
                {
                    "block_type": "repeat_until_end",
                    "id": "blk_repeat_records",
                    "Fields": [
                        {"name": "RecIndex", "type": "uint16_t"},
                        {"name": "RecValue", "type": "int16_t"}
                    ]
                }
            ]
        }

        try:
            with open(bin_path, "w", encoding="utf-8") as f:
                json.dump(binary_template, f, ensure_ascii=False, indent=2)
            self._structures_cache = None
            self._reveal_file_in_explorer(bin_path)
            return True, str(bin_path)
        except Exception as e:
            return False, str(e)


    # === ФАЙЛ: app/models/managers/CmdViewManager.py (ЧАСТЬ 4 ИЗ 4 — КОНЕЦ ФАЙЛА) ===
    def create_empty_structure_template(self, struct_name: str) -> tuple[bool, str]:
        """Создает файл-заготовку визуального отображения в папке ViewStructures/ с инструкцией наверху."""
        if not struct_name:
            return False, "Имя структуры отображения пустое"

        view_path = self.view_structs_dir / f"{struct_name}.json"
        if view_path.exists():
            return False, f"Файл отображения {struct_name}.json уже существует!"

        view_template = {
            "//_COMMENT_//": "ОПИСАНИЕ ВИЗУАЛЬНОГО ОТОБРАЖЕНИЯ (папка ViewStructures/). Определяет View_Name, TopBar и карточки Cards.",
            "//_VIEW_GUIDE_//": [
                "1. 'View_Name': человекочитаемый заголовок окна отображения.",
                "2. 'Target_Structure': имя файла из папки 'Structures/' без '.json'.",
                "3. 'TopBar': список плашек наверху {'source': '<имя_поля_или_id>', 'label': '<подпись>', 'format': 'dec'|'hex'|'bin'}.",
                "4. 'Cards': массив карточек ('label', 'show_mode': 'always' | 'on_data', 'all_data': true|false, 'items').",
                "   Типы элементов в 'items':",
                "   - {'field': 'Temp', 'label': '...'} — отдельное поле (или элемент массива 'Samples[0]');",
                "   - {'bitfields_of': 'Status_Word', 'exclude': [...]} — битовые поля слова;",
                "   - {'block': 'sw_payload', 'exclude': [...]} — все поля блока (в 'exclude' можно указать имя массива целиком без [i]);",
                "   - {'repeat_block': 'blk_repeat_records', 'label': 'Записи', 'max_lines': 8, 'exclude': [...]} — текстовый лог повторяющегося блока до конца пакета (по умолчанию высота 1 строка, расширяется до max_lines и вручную за нижнюю границу при скролле)."
            ],
            "View_Name": "Название отображения",
            "Target_Structure": "Struct1",
            "TopBar": [
                {"source": "disc_packet_type", "label": "Тип пакета", "format": "hex"},
                {"source": "VarDataFlag", "label": "Метод расшифровки", "format": "dec"}
            ],
            "Cards": [
                {
                    "label": "Основные параметры",
                    "show_mode": "always",
                    "items": [
                        {"field": "Temp", "label": "Температура (°C)"},
                        {"block": "sw_payload", "exclude": ["PadBits"]},
                        {"repeat_block": "blk_repeat_records", "label": "Повторяющиеся записи"}
                    ]
                },
                {
                    "label": "Статусы прибора",
                    "show_mode": "on_data",
                    "items": [
                        {"bitfields_of": "Status_Word", "exclude": ["Reserve_Bits"]}
                    ]
                }
            ]
        }

        try:
            with open(view_path, "w", encoding="utf-8") as f:
                json.dump(view_template, f, ensure_ascii=False, indent=2)
            self._views_cache = None
            self._reveal_file_in_explorer(view_path)
            return True, str(view_path)
        except Exception as e:
            return False, str(e)

    def delete_binary_structures(self, names: list[str]) -> bool:
        """Удаляет выбранные JSON-файлы бинарных структур из папки Structures/."""
        if not names or not self.structures_dir.exists():
            return False
        deleted_any = False
        for name in names:
            file_path = self.structures_dir / f"{name}.json"
            if file_path.exists():
                try:
                    file_path.unlink()
                    deleted_any = True
                except Exception as e:
                    print(f"[CmdViewManager] Ошибка удаления {file_path.name}: {e}")
        if deleted_any:
            self._structures_cache = None
        return deleted_any

    def delete_view_structures(self, names: list[str]) -> bool:
        """Удаляет выбранные JSON-файлы визуальных отображений из папки ViewStructures/."""
        if not names or not self.view_structs_dir.exists():
            return False
        deleted_any = False
        for name in names:
            file_path = self.view_structs_dir / f"{name}.json"
            if file_path.exists():
                try:
                    file_path.unlink()
                    deleted_any = True
                except Exception as e:
                    print(f"[CmdViewManager] Ошибка удаления {file_path.name}: {e}")
        if deleted_any:
            self._views_cache = None
        return deleted_any


