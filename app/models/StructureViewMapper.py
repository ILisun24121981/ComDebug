# === ФАЙЛ: app/models/StructureViewMapper.py (ЧАСТЬ 1 ИЗ 2) ===
import re


class StructureViewMapper:
    """
    Модель сопоставления бинарных структур (Structures/) с описаниями отображения (ViewStructures/)
    и форматирования значений (MVC Model, без зависимостей от GUI).
    """

    @staticmethod
    def is_sync_history_relevant(card_meta: dict) -> bool:
        """Проверяет, является ли карточка накопительной (сохраняет строки разных веток/пакетов)."""
        if not isinstance(card_meta, dict):
            return False
        return bool(
            card_meta.get("persistent", False)
            or card_meta.get("all_data", False)
            or card_meta.get("keep_rows", False)
        )

    @staticmethod
    def get_card_branch_key(card_meta: dict, rows: list[dict]) -> tuple:
        """Возвращает ключ ветки блока для раздельного хранения динамической истории."""
        has_block = any(isinstance(it, dict) and "block" in it for it in card_meta.get("items", []))
        if has_block:
            return tuple(r["row_key"] for r in rows)
        return ("default",)

    @staticmethod
    def parse_values_and_colors(raw_values: dict) -> tuple[dict[int, str], dict[int, str]]:
        """Разбирает словарь values на карту текстовых меток и карту цветов."""
        if not isinstance(raw_values, dict):
            return {}, {}
        v_map = {}
        c_map = {}
        for k, entry in raw_values.items():
            try:
                int_k = int(str(k).strip(), 0)
            except ValueError:
                continue
            if isinstance(entry, dict):
                if "label" in entry and entry["label"] is not None:
                    v_map[int_k] = str(entry["label"])
                c_str = str(entry.get("color", "")).strip()
                if c_str:
                    c_map[int_k] = c_str
            else:
                v_map[int_k] = str(entry)
        return v_map, c_map

    @staticmethod
    def to_signed_int(value: int, f_type: str) -> int:
        """Приводит целое число к знаковому представлению в соответствии с Си-типом."""
        f_type_clean = str(f_type).lower().strip()
        is_unsigned = ("unsigned" in f_type_clean) or ("uint" in f_type_clean) or (":" in f_type_clean)
        if is_unsigned:
            return value
        if "int8" in f_type_clean or "char" in f_type_clean:
            return value if value < 128 else value - 256
        if "int16" in f_type_clean or "short" in f_type_clean:
            return value if value < 32768 else value - 65536
        if "int32" in f_type_clean or f_type_clean in ("int", "long"):
            return value if value < 2147483648 else value - 4294967296
        if "int64" in f_type_clean or "long long" in f_type_clean:
            return value if value < 9223372036854775808 else value - 18446744073709551616
        return value

    @classmethod
    def resolve_color_alias(cls, raw_color: str, palette: dict = None) -> str:
        """Если raw_color — псевдоним из словаря colors, возвращает его HEX-код, иначе сам raw_color."""
        clean = str(raw_color or "").strip()
        if not clean:
            return ""
        if isinstance(palette, dict) and clean in palette:
            return str(palette[clean]).strip()
        return clean

    @classmethod
    def resolve_effective_row_color(cls, r_info: dict, current_val, palette: dict = None) -> str:
        """
        Определяет итоговый цвет фона названия и разворачивает псевдонимы из словаря colors:
        1) Приоритет у цвета текущего варианта из values_colors.
        2) Если у варианта цвет не задан — используется базовый цвет поля color.
        3) Если нигде не задан — возвращается пустая строка.
        """
        val_colors = r_info.get("values_colors") or {}
        chosen = ""
        if current_val is not None and isinstance(current_val, int):
            signed_val = cls.to_signed_int(current_val, r_info.get("type", "uint32_t"))
            if signed_val in val_colors and val_colors[signed_val]:
                chosen = val_colors[signed_val]
            elif current_val in val_colors and val_colors[current_val]:
                chosen = val_colors[current_val]
        if not chosen:
            chosen = str(r_info.get("color", "") or "").strip()
        return cls.resolve_color_alias(chosen, palette)

    @classmethod
    def format_value(cls, value, f_type: str, fmt: str, values_map: dict = None) -> str:
        """Форматирует значение поля/бита в dec, hex или bin с учётом знаковости и словаря values_map."""
        if isinstance(value, float):
            return f"{value:.4f}"
        if not isinstance(value, int):
            return str(value)

        f_type_clean = str(f_type).lower().strip()
        if ":" in f_type_clean:
            try:
                bit_len = int(f_type_clean.split(":")[1])
            except Exception:
                bit_len = 8
        else:
            if "8" in f_type_clean or "char" in f_type_clean:
                bit_len = 8
            elif "16" in f_type_clean or "short" in f_type_clean:
                bit_len = 16
            elif "64" in f_type_clean or "long long" in f_type_clean:
                bit_len = 64
            else:
                bit_len = 32

        if fmt == "hex":
            if bit_len <= 8:
                return f"0x{value & 0xFF:02X}"
            if bit_len <= 16:
                return f"0x{value & 0xFFFF:04X}"
            if bit_len <= 32:
                return f"0x{value & 0xFFFFFFFF:08X}"
            return f"0x{value & 0xFFFFFFFFFFFFFFFF:016X}"

        if fmt == "bin":
            if bit_len <= 8:
                return f"0b{value & ((1 << bit_len) - 1):0{bit_len}b}"
            if bit_len <= 16:
                v = value & 0xFFFF
                return f"0b{v >> 8:08b}_{v & 0xFF:08b}"
            v = value & 0xFFFFFFFF
            return f"0b{v >> 24:08b}_{v >> 16 & 0xFF:08b}_{v >> 8 & 0xFF:08b}_{v & 0xFF:08b}"

        dec_val = cls.to_signed_int(value, f_type_clean)
        if values_map and dec_val in values_map:
            return f"{dec_val} ({values_map[dec_val]})"
        return str(dec_val)

    @staticmethod
    def is_name_excluded(field_name: str, exclude_set: set) -> bool:
        """Проверяет, исключено ли поле напрямую или по базовому имени массива (без индекса [i])."""
        if not exclude_set:
            return False
        if field_name in exclude_set:
            return True
        base_name = field_name.split("[", 1)[0]
        return base_name in exclude_set

    @classmethod
    def apply_view_item_override(cls, base_meta: dict, override_meta: dict) -> dict:
        """Накладывает переопределения из ViewStructures (description, color, values) поверх схемы."""
        if not isinstance(override_meta, dict) or not override_meta:
            return base_meta

        merged = dict(base_meta)
        ov_desc = str(override_meta.get("description") or "").strip()
        if ov_desc:
            merged["description"] = ov_desc

        ov_color = str(override_meta.get("color") or "").strip()
        if ov_color:
            merged["color"] = ov_color

        if isinstance(override_meta.get("values"), dict):
            ov_labels, ov_colors = cls.parse_values_and_colors(override_meta["values"])
            merged_labels = dict(base_meta.get("values_map", {}))
            merged_labels.update(ov_labels)
            merged_colors = dict(base_meta.get("values_colors", {}))
            merged_colors.update(ov_colors)
            merged["values_map"] = merged_labels
            merged["values_colors"] = merged_colors

        return merged
    # === ФАЙЛ: app/models/StructureViewMapper.py (ЧАСТЬ 2 ИЗ 2 — КОНЕЦ ФАЙЛА) ===
    @classmethod
    def collect_schema_for_structure(
        cls,
        struct_name: str,
        all_structures: dict,
        visited: set = None
    ) -> tuple[list[dict], dict[str, list[dict]], dict[str, list[dict]], dict[str, str]]:
        """Рекурсивно собирает все поля, битовые поля, блоки и цветовую палитру структуры."""
        if visited is None:
            visited = set()
        if not struct_name or not all_structures or struct_name in visited or struct_name not in all_structures:
            return [], {}, {}, {}
        visited.add(struct_name)

        meta = all_structures[struct_name]
        all_fields = []
        bf_by_parent = {}
        fields_by_block = {}
        palette = {}

        def _extract_bitfields(parent_name: str, bf_list: list):
            res = []
            for bf in bf_list:
                if not isinstance(bf, dict):
                    continue
                if "Variants" in bf and isinstance(bf["Variants"], dict):
                    for var_items in bf["Variants"].values():
                        if isinstance(var_items, list):
                            res.extend(_extract_bitfields(parent_name, var_items))
                elif "name" in bf:
                    w = int(bf.get("width", 1))
                    v_map, c_map = cls.parse_values_and_colors(bf.get("values", {}))
                    res.append({
                        "name": str(bf["name"]).strip(),
                        "type": f"bitfield:{w}",
                        "values_map": v_map,
                        "values_colors": c_map,
                        "color": str(bf.get("color", "")).strip(),
                        "description": str(bf.get("description", "")).strip()
                    })
            if res:
                bf_by_parent.setdefault(parent_name, []).extend(res)
            return res

        def _extract_fields_list(f_list: list) -> list[dict]:
            extracted = []
            arr_re = re.compile(r"^([^\[\]]+)\[(\d+)\]$")
            for f in f_list:
                if not isinstance(f, dict) or "name" not in f:
                    continue
                base_name = str(f["name"]).strip()
                raw_type = str(f.get("type", "uint32_t")).strip()
                arr_match = arr_re.match(raw_type)
                if arr_match:
                    f_type = arr_match.group(1).strip()
                    arr_count = max(1, int(arr_match.group(2)))
                    is_arr = True
                elif "count" in f and int(f["count"]) > 1:
                    f_type = raw_type
                    arr_count = int(f["count"])
                    is_arr = True
                else:
                    f_type = raw_type
                    arr_count = 1
                    is_arr = False

                v_map, c_map = cls.parse_values_and_colors(f.get("values", {}))
                f_color = str(f.get("color", "")).strip()
                f_desc = str(f.get("description", "")).strip()

                for elem_idx in range(arr_count):
                    elem_name = f"{base_name}[{elem_idx}]" if is_arr else base_name
                    extracted.append({
                        "name": elem_name,
                        "type": f_type,
                        "values_map": v_map,
                        "values_colors": c_map,
                        "color": f_color,
                        "description": f_desc
                    })
                    if "bitfields" in f and isinstance(f["bitfields"], list):
                        _extract_bitfields(elem_name, f["bitfields"])
            return extracted

        if isinstance(meta.get("fields"), list):
            all_fields.extend(_extract_fields_list(meta["fields"]))
        elif isinstance(meta.get("Fields"), list):
            all_fields.extend(_extract_fields_list(meta["Fields"]))

        blocks_source = meta.get("blocks") if isinstance(meta.get("blocks"), list) else meta.get("Blocks")
        if isinstance(blocks_source, list):
            for blk in blocks_source:
                if not isinstance(blk, dict):
                    continue
                b_type = str(blk.get("block_type", "")).lower().strip()
                b_id = str(blk.get("id", "")).strip()
                blk_collected = []

                if b_type == "discriminator" and b_id:
                    d_name = str(blk.get("name") or b_id).strip()
                    d_type = str(blk.get("type", "uint8_t")).strip()
                    d_map, d_cmap = cls.parse_values_and_colors(blk.get("values", {}))
                    d_desc = str(blk.get("description", "")).strip()
                    d_color = str(blk.get("color", "")).strip()
                    blk_collected.append({
                        "name": b_id,
                        "type": d_type,
                        "values_map": d_map,
                        "values_colors": d_cmap,
                        "color": d_color,
                        "description": d_desc
                    })
                    if d_name != b_id:
                        blk_collected.append({
                            "name": d_name,
                            "type": d_type,
                            "values_map": d_map,
                            "values_colors": d_cmap,
                            "color": d_color,
                            "description": d_desc
                        })
                elif b_type in ("fields", "repeat_until_end", "repeat"):
                    if "ref_struct" in blk:
                        sub_f, sub_bf, sub_blk, sub_pal = cls.collect_schema_for_structure(
                            blk["ref_struct"], all_structures, visited.copy()
                        )
                        blk_collected.extend(sub_f)
                        palette.update(sub_pal)
                        for k, v in sub_bf.items():
                            bf_by_parent.setdefault(k, []).extend(v)
                        for k, v in sub_blk.items():
                            fields_by_block.setdefault(k, []).extend(v)
                    elif isinstance(blk.get("Fields"), list):
                        blk_collected.extend(_extract_fields_list(blk["Fields"]))

                elif b_type == "switch" and isinstance(blk.get("Variants"), dict):
                    for var_def in blk["Variants"].values():
                        if not isinstance(var_def, dict):
                            continue
                        if "ref_struct" in var_def:
                            sub_f, sub_bf, sub_blk, sub_pal = cls.collect_schema_for_structure(
                                var_def["ref_struct"], all_structures, visited.copy()
                            )
                            blk_collected.extend(sub_f)
                            palette.update(sub_pal)
                            for k, v in sub_bf.items():
                                bf_by_parent.setdefault(k, []).extend(v)
                            for k, v in sub_blk.items():
                                fields_by_block.setdefault(k, []).extend(v)
                        elif isinstance(var_def.get("Fields"), list):
                            blk_collected.extend(_extract_fields_list(var_def["Fields"]))

                all_fields.extend(blk_collected)
                if b_id:
                    fields_by_block.setdefault(b_id, []).extend(blk_collected)

        if isinstance(meta.get("colors"), dict):
            palette.update(meta["colors"])

        visited.discard(struct_name)
        return all_fields, bf_by_parent, fields_by_block, palette

    @classmethod
    def build_initial_card_rows(cls, card_meta: dict, all_structures: dict, target_struct_name: str = "") -> list[dict]:
        """Формирует начальный список строк карточки по описанию из ViewStructures и схеме."""
        all_data = bool(card_meta.get("all_data", False))
        all_fields, bf_by_parent, fields_by_block = ([], {}, {})
        if target_struct_name and all_structures:
            all_fields, bf_by_parent, fields_by_block, _ = cls.collect_schema_for_structure(
                target_struct_name, all_structures
            )

        fields_map = {f["name"]: f for f in all_fields}
        rows = []
        seen_keys = set()

        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue

            if "field" in item:
                f_name = str(item["field"]).strip()
                disp = str(item.get("label") or f_name).strip()
                f_meta = cls.apply_view_item_override(fields_map.get(f_name, {}), item)
                rk = f"fld_{idx}_{f_name}"
                if rk not in seen_keys:
                    seen_keys.add(rk)
                    rows.append({
                        "row_key": rk,
                        "param_name": f_name,
                        "display_label": disp,
                        "description": f_meta.get("description", ""),
                        "color": f_meta.get("color", ""),
                        "value": None,
                        "type": f_meta.get("type", "uint32_t"),
                        "values_map": f_meta.get("values_map", {}),
                        "values_colors": f_meta.get("values_colors", {}),
                        "is_bit": str(f_meta.get("type", "")).startswith("bitfield:")
                    })

            elif all_data and "bitfields_of" in item:
                parent_name = str(item["bitfields_of"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                for bf_raw in bf_by_parent.get(parent_name, []):
                    bf_name = bf_raw["name"]
                    if cls.is_name_excluded(bf_name, exclude_set):
                        continue
                    bf_info = cls.apply_view_item_override(bf_raw, overrides_map.get(bf_name, {}))
                    rk = f"bf_{idx}_{parent_name}_{bf_name}"
                    if rk not in seen_keys:
                        seen_keys.add(rk)
                        rows.append({
                            "row_key": rk,
                            "param_name": bf_name,
                            "display_label": bf_name,
                            "description": bf_info.get("description", ""),
                            "color": bf_info.get("color", ""),
                            "value": None,
                            "type": bf_info["type"],
                            "values_map": bf_info.get("values_map", {}),
                            "values_colors": bf_info.get("values_colors", {}),
                            "is_bit": True
                        })

            elif all_data and "block" in item:
                block_id = str(item["block"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                for f_raw in fields_by_block.get(block_id, []):
                    f_name = f_raw["name"]
                    if cls.is_name_excluded(f_name, exclude_set):
                        continue
                    f_info = cls.apply_view_item_override(f_raw, overrides_map.get(f_name, {}))
                    rk = f"blk_{idx}_{block_id}_{f_name}"
                    if rk not in seen_keys:
                        seen_keys.add(rk)
                        rows.append({
                            "row_key": rk,
                            "param_name": f_name,
                            "display_label": f_name,
                            "description": f_info.get("description", ""),
                            "color": f_info.get("color", ""),
                            "value": None,
                            "type": f_info["type"],
                            "values_map": f_info.get("values_map", {}),
                            "values_colors": f_info.get("values_colors", {}),
                            "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                        })

        return rows

    @classmethod
    def resolve_card_rows_from_data(cls, card_meta: dict, unpacked_data: dict) -> list[dict]:
        """Извлекает актуальные строки параметров карточки из распакованного пакета."""
        items_dict = unpacked_data.get("items", {})
        bitfields_dict = unpacked_data.get("bitfields", {})
        blocks_dict = unpacked_data.get("blocks", {})

        rows = []
        for idx, item in enumerate(card_meta.get("items", [])):
            if not isinstance(item, dict):
                continue

            if "field" in item:
                f_name = str(item["field"]).strip()
                if f_name in items_dict:
                    f_info = cls.apply_view_item_override(items_dict[f_name], item)
                    disp = str(item.get("label") or f_info.get("name") or f_name).strip()
                    rows.append({
                        "row_key": f"fld_{idx}_{f_name}",
                        "param_name": f_name,
                        "display_label": disp,
                        "description": f_info.get("description", ""),
                        "color": f_info.get("color", ""),
                        "value": f_info["value"],
                        "type": f_info["type"],
                        "values_map": f_info.get("values_map", {}),
                        "values_colors": f_info.get("values_colors", {}),
                        "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                    })

            elif "bitfields_of" in item:
                parent_name = str(item["bitfields_of"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                if parent_name in bitfields_dict:
                    for bf_raw in bitfields_dict[parent_name]:
                        bf_name = bf_raw["name"]
                        if cls.is_name_excluded(bf_name, exclude_set):
                            continue
                        bf_info = cls.apply_view_item_override(
                            bf_raw, overrides_map.get(bf_name, {})
                        )
                        rows.append({
                            "row_key": f"bf_{idx}_{parent_name}_{bf_name}",
                            "param_name": bf_name,
                            "display_label": bf_name,
                            "description": bf_info.get("description", ""),
                            "color": bf_info.get("color", ""),
                            "value": bf_info["value"],
                            "type": bf_info["type"],
                            "values_map": bf_info.get("values_map", {}),
                            "values_colors": bf_info.get("values_colors", {}),
                            "is_bit": True
                        })

            elif "block" in item:
                block_id = str(item["block"]).strip()
                exclude_set = set(item.get("exclude", []))
                overrides_map = item.get("overrides", {}) if isinstance(item.get("overrides"), dict) else {}
                if block_id in blocks_dict:
                    for f_raw in blocks_dict[block_id].get("fields", []):
                        f_name = f_raw["name"]
                        if cls.is_name_excluded(f_name, exclude_set):
                            continue
                        f_info = cls.apply_view_item_override(
                            f_raw, overrides_map.get(f_name, {})
                        )
                        rows.append({
                            "row_key": f"blk_{idx}_{block_id}_{f_name}",
                            "param_name": f_name,
                            "display_label": f_name,
                            "description": f_info.get("description", ""),
                            "color": f_info.get("color", ""),
                            "value": f_info["value"],
                            "type": f_info["type"],
                            "values_map": f_info.get("values_map", {}),
                            "values_colors": f_info.get("values_colors", {}),
                            "is_bit": str(f_info.get("type", "")).startswith("bitfield:")
                        })

        return rows

    @staticmethod
    def resolve_card_repeat_entries(card_meta: dict, unpacked_data: dict) -> list[dict]:
        """Извлекает данные всех repeat_block, привязанных к карточке."""
        repeat_dict = unpacked_data.get("repeat_blocks", {})
        result = []
        for item in card_meta.get("items", []):
            if not isinstance(item, dict) or "repeat_block" not in item:
                continue
            block_id = str(item["repeat_block"]).strip()
            if block_id in repeat_dict:
                blk_data = repeat_dict[block_id]
                result.append({
                    "block_id": block_id,
                    "records": blk_data.get("records", []),
                    "trailing_bytes": int(blk_data.get("trailing_bytes", 0))
                })
        return result

    @classmethod
    def format_repeat_history_text(cls, frames: list[dict], fmt_type: str, exclude_set: set) -> str:
        """Форматирует историю пакетов повторяющегося блока в многострочный текст."""
        if not frames:
            return ""
        packet_blocks = []
        for frame in frames:
            lines = []
            ts = frame.get("timestamp", "")
            if ts:
                lines.append(f"[{ts}]")
            for rec in frame.get("records", []):
                parts = []
                for f_info in rec.get("fields", []):
                    f_name = f_info.get("name", "")
                    if cls.is_name_excluded(f_name, exclude_set):
                        continue
                    val_str = cls.format_value(
                        f_info.get("value"),
                        f_info.get("type", "uint32_t"),
                        fmt_type,
                        f_info.get("values_map", {})
                    )
                    parts.append(f"{f_name}: {val_str}")
                if parts:
                    lines.append(", ".join(parts))

            trailing = int(frame.get("trailing_bytes", 0))
            if trailing > 0:
                lines.append(f"В пакете осталось {trailing} байт")

            if lines:
                packet_blocks.append("\n".join(lines))

        return "\n────────────────────\n".join(packet_blocks)
