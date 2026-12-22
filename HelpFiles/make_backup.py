from datetime import datetime
from pathlib import Path
import subprocess
import sys
import zipfile

# Папка HelpFiles, где лежит скрипт
SCRIPT_DIR = Path(__file__).resolve().parent
# Корень проекта (на уровень выше)
PROJECT_ROOT = SCRIPT_DIR.parent
# Папка для сохранения архивов
BACKUPS_DIR = PROJECT_ROOT / "Backups"

# Скрипт генерации дерева структуры
TREE_SCRIPT = SCRIPT_DIR / "FolderStructureTree.py"

# Элементы из корня проекта для архивации (включая всю папку HelpFiles)
ITEMS_TO_BACKUP = [
    "app",
    "Config"
    "Structures",
    "ViewStructures",
    "ViewMappings",
    "HelpFiles",
    "main.py",
]

EXCLUDE_DIRS = {"__pycache__"}
EXCLUDE_EXTS = {".pyc", ".pyo"}


def update_structure_tree() -> None:
    if not TREE_SCRIPT.exists():
        print(f"[Предупреждение] Скрипт {TREE_SCRIPT.name} не найден, пропускаем обновление structure.txt.")
        return

    print("Обновление structure.txt...")
    subprocess.run([sys.executable, str(TREE_SCRIPT)], check=True)


def create_backup() -> Path:
    update_structure_tree()

    # Создаём папку Backups, если она ещё не существует
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    archive_path = BACKUPS_DIR / f"ComDebug_{timestamp}.zip"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item_name in ITEMS_TO_BACKUP:
            target = PROJECT_ROOT / item_name

            if not target.exists():
                print(f"[Пропущено] Не найден элемент: {item_name}")
                continue

            if target.is_file():
                zf.write(target, arcname=target.relative_to(PROJECT_ROOT))
            elif target.is_dir():
                for file_path in target.rglob("*"):
                    if not file_path.is_file():
                        continue
                    if any(part in EXCLUDE_DIRS for part in file_path.parts):
                        continue
                    if file_path.suffix.lower() in EXCLUDE_EXTS:
                        continue

                    zf.write(file_path, arcname=file_path.relative_to(PROJECT_ROOT))

    return archive_path


if __name__ == "__main__":
    result = create_backup()
    print(f"Готово! Архив создан: {result}")
