# === ФАЙЛ: app/models/BinaryStructureParser.py (ЧАСТЬ 1 ИЗ 3) ===
import copy
import struct
import re

class StructureDefinitionError(ValueError):
    """Invalid binary structure definition."""

class BinaryStructureParser:
    """
    Чистый бинарный парсер структур данных Си (без зависимостей от GUI).
    Распаковывает статические (Fields) и динамические (Blocks: fields, discriminator, switch)
    структуры из папки Structures/ и возвращает унифицированный словарь значений.
    """

    def __init__(self):
        self.c_type_mapping = {
            "uint32_t": "I", "unsigned int": "I", "unsigned long": "I",
            "int32_t": "i", "int": "i", "long": "i",
            "uint16_t": "H", "unsigned short": "H",
            "int16_t": "h", "short": "h",
            "uint8_t": "B", "unsigned char": "B",
            "int8_t": "b", "char": "b", "signed char": "b",
            "uint64_t": "Q", "unsigned long long": "Q",
            "int64_t": "q", "long long": "q",
            "float": "f",
            "double": "d"
        }

    @staticmethod
    def parse_int_key(key_str: str) -> int:
        s = str(key_str).strip()
        if s.lower().startswith("0x"):
            return int(s, 16)
        return int(s)

    @classmethod
    def normalize_values_and_colors(cls, raw_values: dict) -> tuple[dict[int, str], dict[int, str]]:
        """
        Разбирает словарь values. Поддерживает как простые строки {"0": "Норма"},
        так и объекты с цветом {"1": {"label": "Авария", "color": "#FDECEA"}}.
        """
        if not isinstance(raw_values, dict):
            return {}, {}
        labels_map = {}
        colors_map = {}
        for k, entry in raw_values.items():
            try:
                int_k = cls.parse_int_key(k)
            except ValueError:
                continue

            if isinstance(entry, dict):
                if "label" in entry and entry["label"] is not None:
                    labels_map[int_k] = str(entry["label"])
                color_val = str(entry.get("color", "")).strip()
                if color_val:
                    colors_map[int_k] = color_val
            else:
                labels_map[int_k] = str(entry)
        return labels_map, colors_map

    @classmethod
    def normalize_values_map(cls, raw_values: dict) -> dict[int, str]:
        labels_map, _ = cls.normalize_values_and_colors(raw_values)
        return labels_map

    @classmethod
    def _apply_bitfields_overrides(cls, bitfields_list: list, bf_overrides: dict):
        if not isinstance(bitfields_list, list) or not isinstance(bf_overrides, dict):
            return
        for bf in bitfields_list:
            if not isinstance(bf, dict):
                continue
            if "discriminator_id" in bf and "Variants" in bf:
                for sub_list in bf.get("Variants", {}).values():
                    if isinstance(sub_list, list):
                        cls._apply_bitfields_overrides(sub_list, bf_overrides)
                continue
            bf_name = bf.get("name")
            if bf_name in bf_overrides and isinstance(bf_overrides[bf_name], dict):
                bf.update(copy.deepcopy(bf_overrides[bf_name]))

    @classmethod
    def resolve_fields_source(cls, block_or_variant: dict, all_structures: dict) -> list:
        """Извлекает список полей из ref_struct (с наложением overrides) или из Fields."""
        ref_name = block_or_variant.get("ref_struct")
        if ref_name and ref_name not in all_structures:
            raise StructureDefinitionError(f"Не найдена структура {ref_name!r}")
        if ref_name and ref_name in all_structures:
            base_fields = copy.deepcopy(all_structures[ref_name].get("fields", []))
            overrides = block_or_variant.get("overrides", {})
            if isinstance(overrides, dict) and overrides:
                for field in base_fields:
                    f_name = field.get("name")
                    if f_name in overrides and isinstance(overrides[f_name], dict):
                        ov_copy = copy.deepcopy(overrides[f_name])
                        bf_overrides = ov_copy.pop("bitfields_overrides", None)
                        field.update(ov_copy)
                        if bf_overrides and isinstance(field.get("bitfields"), list):
                            cls._apply_bitfields_overrides(field["bitfields"], bf_overrides)
            return base_fields
        return block_or_variant.get("Fields", [])

    def _extract_bitfields_recursive(
        self,
        container_val: int,
        bitfields_defs: list,
        discriminators_values: dict,
        all_items_report: dict,
        out_bits_list: list
    ):
        """Рекурсивно извлекает битовые поля, битовые дискриминаторы и условные битовые ветки."""
        if not isinstance(bitfields_defs, list):
            return

        for bf in bitfields_defs:
            if not isinstance(bf, dict):
                continue

            if "discriminator_id" in bf and "Variants" in bf:
                disc_id = bf.get("discriminator_id", "")
                if disc_id not in discriminators_values:
                    continue
                disc_val = discriminators_values[disc_id]
                variants = bf.get("Variants", {})

                matched_sub_list = None
                for key_str, sub_defs in variants.items():
                    try:
                        if self.parse_int_key(key_str) == disc_val:
                            matched_sub_list = sub_defs
                            break
                    except ValueError:
                        continue

                if isinstance(matched_sub_list, list):
                    self._extract_bitfields_recursive(
                        container_val,
                        matched_sub_list,
                        discriminators_values,
                        all_items_report,
                        out_bits_list
                    )
                continue

            bf_name = bf.get("name", "bit_field")
            bf_offset = int(bf.get("offset", 0))
            bf_width = int(bf.get("width", 1))
            bf_values, bf_val_colors = self.normalize_values_and_colors(bf.get("values", {}))
            bf_desc = str(bf.get("description", "")).strip()
            bf_color = str(bf.get("color", "")).strip()

            mask = (1 << bf_width) - 1
            bf_val = int((container_val >> bf_offset) & mask)

            disc_id = bf.get("id")
            if disc_id:
                discriminators_values[disc_id] = bf_val

            info = {
                "name": bf_name,
                "type": f"bitfield:{bf_width}",
                "value": bf_val,
                "values_map": bf_values,
                "values_colors": bf_val_colors,
                "color": bf_color,
                "matched_label": bf_values.get(bf_val, ""),
                "description": bf_desc
            }
            out_bits_list.append(info)
            all_items_report[bf_name] = info
            if disc_id:
                all_items_report[disc_id] = info
# === ФАЙЛ: app/models/BinaryStructureParser.py (ЧАСТЬ 2 ИЗ 3) ===
    def _unpack_fields_sequence(
        self,
        fields_list: list,
        payload_bytes: bytes,
        offset: int,
        byte_order_marker: str,
        discriminators_values: dict,
        all_items_report: dict,
        bitfields_by_parent: dict
    ) -> tuple[bool, int, list[dict]]:
        """Распаковывает последовательность Си-полей (включая массивы type[N] и count) начиная с offset."""
        if not fields_list:
            return True, offset, []

        bitfield_pattern = re.compile(r"^([^:]+):(\d+)$")
        array_pattern = re.compile(r"^([^\[\]]+)\[(\d+)\]$")
        format_parts = [byte_order_marker]
        queue = []

        current_bit_container_size = 0
        current_bit_accumulated = 0

        if not isinstance(fields_list, list):
            raise StructureDefinitionError("Fields должен быть списком")
        for field in fields_list:
            if not isinstance(field, dict) or "type" not in field:
                raise StructureDefinitionError("Поле без корректного описания type")
            raw_type = str(field.get("type", "uint32_t")).strip()
            f_name = field.get("name", "Unknown")
            f_id = field.get("id")
            f_desc = str(field.get("description", "")).strip()
            f_color = str(field.get("color", "")).strip()
            values_map, values_colors = self.normalize_values_and_colors(field.get("values", {}))
            sub_bitfields = field.get("bitfields", [])

            arr_match = array_pattern.match(raw_type)
            if arr_match:
                f_type = arr_match.group(1).strip()
                arr_count = int(arr_match.group(2))
                is_array = True
            elif "count" in field and int(field["count"]) > 1:
                f_type = raw_type
                arr_count = int(field["count"])
                is_array = True
            else:
                f_type = raw_type
                arr_count = 1
                is_array = False

            if "count" in field and (isinstance(field["count"], bool) or int(field["count"]) < 1):
                raise StructureDefinitionError(f"Некорректный count: {f_name}")
            if arr_count < 1:
                raise StructureDefinitionError(f"Пустой массив: {f_name}")
            bit_match = bitfield_pattern.match(f_type)
            base_type = bit_match.group(1).strip() if bit_match else f_type
            if base_type not in self.c_type_mapping:
                raise StructureDefinitionError(f"Неизвестный тип {base_type!r}: {f_name}")
            fmt = self.c_type_mapping[base_type]
            if bit_match and (fmt in "fd" or not 1 <= int(bit_match.group(2)) <= struct.calcsize(fmt)*8):
                raise StructureDefinitionError(f"Некорректная ширина битового поля: {f_name}")
            self._validate_bits(sub_bitfields, struct.calcsize(fmt)*8, fmt not in "fd")
            if arr_count > max(1, (len(payload_bytes)-offset)*8):
                return False, offset, []

            for elem_idx in range(arr_count):
                elem_name = f"{f_name}[{elem_idx}]" if is_array else f_name
                elem_id = f"{f_id}[{elem_idx}]" if (f_id and is_array) else f_id

                if bit_match:
                    base_c_type = bit_match.group(1).strip()
                    bit_width = int(bit_match.group(2))
                    sample_fmt = self.c_type_mapping[base_c_type]
                    container_bytes = struct.calcsize(sample_fmt)

                    if current_bit_container_size != container_bytes or current_bit_accumulated + bit_width > (container_bytes * 8):
                        format_parts.append(sample_fmt)
                        current_bit_container_size = container_bytes
                        current_bit_accumulated = 0

                    queue.append({
                        "id": elem_id,
                        "name": elem_name,
                        "type": f_type,
                        "description": f_desc,
                        "color": f_color,
                        "values_map": values_map,
                        "values_colors": values_colors,
                        "bitfields": [],
                        "fmt_idx": len(format_parts) - 2,
                        "bit_offset": current_bit_accumulated,
                        "bit_mask": (1 << bit_width) - 1,
                        "is_bit": True
                    })
                    current_bit_accumulated += bit_width
                else:
                    current_bit_container_size = 0
                    fmt_char = self.c_type_mapping[f_type]
                    format_parts.append(fmt_char)

                    queue.append({
                        "id": elem_id,
                        "name": elem_name,
                        "type": f_type,
                        "description": f_desc,
                        "color": f_color,
                        "values_map": values_map,
                        "values_colors": values_colors,
                        "bitfields": copy.deepcopy(sub_bitfields) if isinstance(sub_bitfields, list) else [],
                        "fmt_idx": len(format_parts) - 2,
                        "is_bit": False
                    })

        fmt_string = "".join(format_parts)
        try:
            expected_size = struct.calcsize(fmt_string)
        except Exception as e:
            print(f"[BinaryStructureParser] Ошибка calcsize '{fmt_string}': {e}")
            return False, offset, []

        if offset + expected_size > len(payload_bytes):
            return False, offset, []

        try:
            slice_bytes = bytes(payload_bytes[offset: offset + expected_size])
            unpacked_raw = struct.unpack(fmt_string, slice_bytes)

            extracted_list = []
            for item in queue:
                raw_val = unpacked_raw[item["fmt_idx"]]
                val = int((raw_val >> item["bit_offset"]) & item["bit_mask"]) if item["is_bit"] else raw_val

                if item["id"]:
                    discriminators_values[item["id"]] = val

                field_info = {
                    "name": item["name"],
                    "type": item["type"],
                    "value": val,
                    "values_map": item["values_map"],
                    "values_colors": item["values_colors"],
                    "color": item["color"],
                    "matched_label": item["values_map"].get(val, ""),
                    "description": item["description"]
                }
                extracted_list.append(field_info)
                all_items_report[item["name"]] = field_info
                if item["id"]:
                    all_items_report[item["id"]] = field_info

                if item["bitfields"] and isinstance(val, int):
                    bits_out = []
                    self._extract_bitfields_recursive(
                        val,
                        item["bitfields"],
                        discriminators_values,
                        all_items_report,
                        bits_out
                    )
                    bitfields_by_parent[item["name"]] = bits_out

            return True, offset + expected_size, extracted_list
        except Exception as e:
            print(f"[BinaryStructureParser] Исключение распаковки: {e}")
            return False, offset, []

# === ФАЙЛ: app/models/BinaryStructureParser.py (ЧАСТЬ 3 ИЗ 3 — КОНЕЦ ФАЙЛА) ===
    @classmethod
    def _collect_colors_palette(cls, struct_name: str, all_structures: dict, visited: set = None) -> dict[str, str]:
        if visited is None:
            visited = set()
        if not struct_name or struct_name in visited or struct_name not in all_structures:
            return {}
        visited.add(struct_name)

        meta = all_structures[struct_name]
        palette = {}

        blocks = meta.get("blocks", [])
        if isinstance(blocks, list):
            for blk in blocks:
                if not isinstance(blk, dict):
                    continue
                b_type = str(blk.get("block_type", "")).lower().strip()
                if b_type in ("fields", "repeat_until_end", "repeat") and "ref_struct" in blk:
                    palette.update(cls._collect_colors_palette(blk["ref_struct"], all_structures, visited.copy()))
                elif b_type == "switch" and isinstance(blk.get("Variants"), dict):
                    for var_def in blk["Variants"].values():
                        if isinstance(var_def, dict) and "ref_struct" in var_def:
                            palette.update(cls._collect_colors_palette(var_def["ref_struct"], all_structures, visited.copy()))

        if isinstance(meta.get("colors"), dict):
            palette.update(meta["colors"])

        visited.discard(struct_name)
        return palette

    @classmethod
    def _validate_bits(cls, definitions, bits, integral):
        if not isinstance(definitions, list):
            raise StructureDefinitionError("bitfields должен быть списком")
        for bf in definitions:
            if not isinstance(bf, dict):
                raise StructureDefinitionError("Некорректное битовое поле")
            if "discriminator_id" in bf and "Variants" in bf:
                for branch in bf["Variants"].values():
                    cls._validate_bits(branch, bits, integral)
                continue
            offset, width = int(bf.get("offset", 0)), int(bf.get("width", 1))
            if not integral or offset < 0 or width < 1 or offset + width > bits:
                raise StructureDefinitionError(f"Битовое поле вне границ: {bf.get('name', '?')}")

    def unpack(self, struct_name, all_structures, payload_bytes, byte_order_marker):
        try:
            if byte_order_marker not in ("<", ">", "!", "=", "@"):
                raise StructureDefinitionError("Некорректный порядок байтов")
            return self._unpack_impl(struct_name, all_structures, payload_bytes, byte_order_marker)
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, struct.error) as exc:
            return {"structure_name": struct_name, "colors": {}, "items": {}, "bitfields": {},
                    "blocks": {}, "repeat_blocks": {}, "unpack_warning": f"Ошибка описания структуры {struct_name!r}: {exc}"}

    def _unpack_impl(
        self,
        struct_name: str,
        all_structures: dict,
        payload_bytes: bytes,
        byte_order_marker: str
    ) -> dict | None:
        """
        Распаковывает структуру по имени из all_structures.
        Поддерживает блоки fields, discriminator, switch и repeat_until_end.
        Фиксирует unpack_warning при нехватке байт для разбора структуры.
        """
        if struct_name not in all_structures:
            return None

        struct_meta = all_structures[struct_name]
        palette = self._collect_colors_palette(struct_name, all_structures)
        discriminators_values = {}
        all_items = {}
        bitfields_by_parent = {}
        blocks_report = {}
        repeat_blocks_report = {}
        unpack_warning = None

        if struct_meta.get("type", "static") != "dynamic":
            fields_list = struct_meta.get("fields", [])
            ok, _, extracted = self._unpack_fields_sequence(
                fields_list, payload_bytes, 0, byte_order_marker,
                discriminators_values, all_items, bitfields_by_parent
            )
            if not ok:
                return {
                    "structure_name": struct_name,
                    "colors": palette,
                    "items": {},
                    "bitfields": {},
                    "blocks": {},
                    "repeat_blocks": {},
                    "unpack_warning": f"Недостаточно данных для структуры '{struct_name}' (получено {len(payload_bytes)} байт)"
                }

            blocks_report["main"] = {
                "label": struct_name,
                "fields": extracted
            }
            return {
                "structure_name": struct_name,
                "colors": palette,
                "items": all_items,
                "bitfields": bitfields_by_parent,
                "blocks": blocks_report,
                "repeat_blocks": repeat_blocks_report,
                "unpack_warning": None
            }

        blocks = struct_meta.get("blocks", [])
        cursor = 0

        for block_idx, block in enumerate(blocks):
            b_type = str(block.get("block_type", "fields")).lower().strip()
            b_id = block.get("id") or f"block_{block_idx}"

            if b_type == "fields":
                fields_list = self.resolve_fields_source(block, all_structures)
                ok, new_cursor, extracted = self._unpack_fields_sequence(
                    fields_list, payload_bytes, cursor, byte_order_marker,
                    discriminators_values, all_items, bitfields_by_parent
                )
                if not ok:
                    unpack_warning = f"Недостаточно данных в блоке '{b_id}' структуры '{struct_name}' (получено {len(payload_bytes)} байт)"
                    break
                cursor = new_cursor
                blocks_report[b_id] = {
                    "label": block.get("label", b_id),
                    "fields": extracted
                }

            elif b_type in ("repeat_until_end", "repeat"):
                fields_list = self.resolve_fields_source(block, all_structures)
                records = []
                if fields_list:
                    while cursor < len(payload_bytes):
                        local_disc = dict(discriminators_values)
                        local_items = {}
                        local_bf = {}
                        ok, new_cursor, extracted = self._unpack_fields_sequence(
                            fields_list, payload_bytes, cursor, byte_order_marker,
                            local_disc, local_items, local_bf
                        )
                        if not ok or new_cursor <= cursor:
                            break
                        cursor = new_cursor
                        records.append({
                            "fields": extracted,
                            "bitfields": local_bf
                        })

                trailing_bytes = max(0, len(payload_bytes) - cursor)
                if trailing_bytes > 0:
                    unpack_warning = f"Недостаточно данных для записи блока '{b_id}' (осталось {trailing_bytes} байт)"
                cursor = len(payload_bytes)
                repeat_blocks_report[b_id] = {
                    "label": block.get("label", b_id),
                    "records": records,
                    "trailing_bytes": trailing_bytes
                }

            elif b_type == "discriminator":
                disc_id = block.get("id", f"disc_{block_idx}")
                disc_name = block.get("name", disc_id)
                disc_type = str(block.get("type", "uint8_t")).strip()
                disc_desc = str(block.get("description", "")).strip()
                disc_color = str(block.get("color", "")).strip()
                disc_values, disc_val_colors = self.normalize_values_and_colors(block.get("values", {}))

                temp_field = [{
                    "id": disc_id,
                    "name": disc_name,
                    "type": disc_type,
                    "description": disc_desc,
                    "color": disc_color,
                    "values": block.get("values", {})
                }]
                ok, new_cursor, extracted = self._unpack_fields_sequence(
                    temp_field, payload_bytes, cursor, byte_order_marker,
                    discriminators_values, all_items, bitfields_by_parent
                )
                if not ok or not extracted:
                    unpack_warning = f"Недостаточно данных для чтения дискриминатора '{disc_id}' (получено {len(payload_bytes)} байт)"
                    break
                cursor = new_cursor

                val = extracted[0]["value"]
                discriminators_values[disc_id] = val
                info = {
                    "name": disc_name,
                    "type": disc_type,
                    "value": val,
                    "values_map": disc_values,
                    "values_colors": disc_val_colors,
                    "color": disc_color,
                    "matched_label": disc_values.get(val, ""),
                    "description": disc_desc
                }
                all_items[disc_id] = info
                all_items[disc_name] = info

            elif b_type == "switch":
                disc_id = block.get("discriminator_id", "")
                if disc_id not in discriminators_values:
                    unpack_warning = f"Отсутствует дискриминатор '{disc_id}' для блока '{b_id}'"
                    break

                disc_val = discriminators_values[disc_id]
                variants = block.get("Variants", {})

                matched_variant = None
                for key_str, var_meta in variants.items():
                    try:
                        if self.parse_int_key(key_str) == disc_val:
                            matched_variant = var_meta
                            break
                    except ValueError:
                        continue

                if matched_variant is None:
                    if disc_id in all_items and not all_items[disc_id]["matched_label"]:
                        all_items[disc_id]["matched_label"] = "Неизвестный код"
                    blocks_report[b_id] = {
                        "label": f"Неизвестный вариант (0x{disc_val:X})",
                        "fields": []
                    }
                    break

                var_label = matched_variant.get("label") or matched_variant.get("ref_struct") or f"Вариант 0x{disc_val:X}"
                if disc_id in all_items and not all_items[disc_id]["matched_label"]:
                    all_items[disc_id]["matched_label"] = var_label

                fields_list = self.resolve_fields_source(matched_variant, all_structures)
                ok, new_cursor, extracted = self._unpack_fields_sequence(
                    fields_list, payload_bytes, cursor, byte_order_marker,
                    discriminators_values, all_items, bitfields_by_parent
                )
                if not ok:
                    unpack_warning = f"Недостаточно данных в ветке '{var_label}' блока '{b_id}' (получено {len(payload_bytes)} байт)"
                    break
                cursor = new_cursor

                blocks_report[b_id] = {
                    "label": var_label,
                    "fields": extracted
                }

            else:
                raise StructureDefinitionError(f"Неизвестный тип блока: {b_type}")

        return {
            "structure_name": struct_name,
            "colors": palette,
            "items": all_items,
            "bitfields": bitfields_by_parent,
            "blocks": blocks_report,
            "repeat_blocks": repeat_blocks_report,
            "unpack_warning": unpack_warning
        }


