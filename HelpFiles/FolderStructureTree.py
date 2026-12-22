import os
from pathlib import Path

# Папка HelpFiles, где лежит этот скрипт
SCRIPT_DIR = Path(__file__).resolve().parent
# Корень проекта (на уровень выше HelpFiles)
PROJECT_ROOT = SCRIPT_DIR.parent
# Целевая папка для построения дерева
TARGET_APP_DIR = PROJECT_ROOT / "app"


def generate_tree(path: Path, indent="", lines=None):
    if lines is None:
        lines = []

    if any(part in {"__pycache__", ".idea", ".git"} for part in path.parts):
        return lines

    try:
        items = os.listdir(path)
    except PermissionError:
        return lines

    # Сортируем: сначала папки, затем файлы
    items.sort(key=lambda x: (not (path / x).is_dir(), x.lower()))

    # Исключаем __pycache__ и служебные файлы
    items = [item for item in items if item not in {"__pycache__", "tree_clean.py", Path(__file__).name}]

    for i, item in enumerate(items):
        full_path = path / item
        is_last = (i == len(items) - 1)

        marker = "└── " if is_last else "├── "
        lines.append(f"{indent}{marker}{item}")

        if full_path.is_dir():
            next_indent = indent + ("    " if is_last else "│   ")
            generate_tree(full_path, next_indent, lines)

    return lines


if __name__ == "__main__":
    if not TARGET_APP_DIR.exists():
        print(f"[Ошибка] Папка не найдена: {TARGET_APP_DIR}")
    else:
        output_lines = ["app"]
        generate_tree(TARGET_APP_DIR, lines=output_lines)

        # Сохраняем structure.txt в папку HelpFiles (рядом со скриптом)
        output_file = SCRIPT_DIR / "structure.txt"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines) + "\n")

        print(f"[Успешно] Структура папки app сохранена в файл: {output_file}")
