# === ФАЙЛ: app/models/managers/LogManager.py (ЧАСТЬ 1 ИЗ 1 — ЦЕЛИКОМ) ===
import datetime
import pathlib
import re
import sys

class LogManager:
    """
    Модель управления файловыми журналами (MVC Model).
    Обеспечивает сохранение общего лога трафика и потоковую запись логов отдельных карточек.
    """

    MAX_FILENAME_CHARS = 240
    MAX_FULL_PATH_CHARS = 255

    def __init__(self):
        if getattr(sys, 'frozen', False):
            base_dir = pathlib.Path(sys.executable).resolve().parent
        else:
            base_dir = pathlib.Path(__file__).resolve().parents[3]
        self.logs_dir = base_dir / "Logs"
        self.logs_dir.mkdir(exist_ok=True)

    @staticmethod
    def sanitize_filename_part(raw_text: str) -> str:
        """Очищает строку от запрещенных в именах файлов символов."""
        if not raw_text:
            return ""
        cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(raw_text).strip())
        cleaned = re.sub(r"\s+", "_", cleaned)
        cleaned = re.sub(r"_+", "_", cleaned).strip("_.")
        return cleaned

    def prepare_card_log_naming(self, view_name: str, card_label: str) -> tuple[str, int]:
        """
        Формирует базовое имя файла '<View>_<Card>_YYYYMMDD_HHMMSS.txt'
        и вычисляет максимально допустимую длину пользовательского префикса.
        """
        self.logs_dir.mkdir(exist_ok=True)
        safe_view = self.sanitize_filename_part(view_name) or "View"
        safe_card = self.sanitize_filename_part(card_label) or "Card"
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        base_filename = f"{safe_view}_{safe_card}_{timestamp}.txt"

        dir_str_len = len(str(self.logs_dir.resolve())) + 1
        by_path_limit = self.MAX_FULL_PATH_CHARS - dir_str_len - len(base_filename) - 1
        by_name_limit = self.MAX_FILENAME_CHARS - len(base_filename) - 1
        max_prefix_len = max(0, min(by_path_limit, by_name_limit))
        return base_filename, max_prefix_len

    def build_card_log_path(self, base_filename: str, user_prefix: str = "") -> pathlib.Path:
        """Собирает итоговый путь к файлу лога карточки с учетом пользовательского префикса."""
        self.logs_dir.mkdir(exist_ok=True)
        safe_prefix = self.sanitize_filename_part(user_prefix)
        if safe_prefix:
            final_name = f"{safe_prefix}_{base_filename}"
        else:
            final_name = base_filename
        return self.logs_dir / final_name

    @staticmethod
    def _escape_csv_cell(value: str) -> str:
        text = str(value if value is not None else "—")
        if any(ch in text for ch in (",", '"', "\n", "\r")):
            return '"' + text.replace('"', '""') + '"'
        return text

    def write_card_log_header(self, file_path: pathlib.Path, field_names: list[str]) -> bool:
        """Создает файл лога карточки и записывает строку заголовков 'Time,Поле1,Поле2,...'."""
        try:
            file_path.parent.mkdir(exist_ok=True)
            header_cells = ["Time"] + [self._escape_csv_cell(name) for name in field_names]
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(",".join(header_cells) + "\n")
            return True
        except Exception as e:
            print(f"[LogManager] Ошибка создания заголовка лога карточки {file_path.name}: {e}")
            return False

    def append_card_log_row(self, file_path: pathlib.Path, timestamp_str: str, values: list[str]) -> bool:
        """Дописывает одну строку телеметрии 'HH:MM:SS.mmm,знач1,знач2,...' в конец файла лога."""
        try:
            row_cells = [timestamp_str] + [self._escape_csv_cell(v) for v in values]
            with open(file_path, "a", encoding="utf-8") as f:
                f.write(",".join(row_cells) + "\n")
            return True
        except Exception as e:
            print(f"[LogManager] Ошибка записи строки лога карточки {file_path.name}: {e}")
            return False

    def write_log_to_file(self, file_path_str: str, text_content: str) -> bool:
        """
        Физически перезаписывает или создает текстовый файл с переданным контентом.
        Возвращает True в случае успеха, иначе генерирует исключение для обработки выше.
        """
        if not file_path_str:
            return False

        file_path = pathlib.Path(file_path_str)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(text_content)

        return True
