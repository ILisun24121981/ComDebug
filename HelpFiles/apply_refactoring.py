"""Трёхстороннее обновление ComDebug по двум полным ZIP-снимкам. Python 3.9+, без зависимостей."""
from pathlib import Path, PurePosixPath
from datetime import datetime
import os
import stat
import tempfile
import zipfile

SCRIPT_VERSION = "3.0.0"
ROOT = Path(__file__).resolve().parent.parent
MANAGED = {'app', 'Structures', 'ViewStructures', 'ViewMappings', 'HelpFiles', 'main.py'}
PROTECTED = {'HelpFiles/apply_refactoring.py', 'HelpFiles/make_backup.py'}


def managed(name):
    p = PurePosixPath(name)
    return (p.parts[0] in MANAGED and name.casefold() not in {x.casefold() for x in PROTECTED}
            and '__pycache__' not in p.parts and p.suffix.lower() not in {'.pyc', '.pyo'})


def target(name):
    p = ROOT / name
    for part in [p, *p.parents]:
        if part == ROOT:
            break
        if part.is_symlink() or getattr(part, 'is_junction', lambda: False)():
            raise ValueError(f'Ссылка или junction: {part}')
    if not p.resolve().is_relative_to(ROOT):
        raise ValueError(f'Путь вне проекта: {name}')
    return p


def snapshot(archive):
    result = {}
    seen = set()
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('Повреждённый архив')
        for info in z.infolist():
            name = info.filename.rstrip('/')
            p = PurePosixPath(name)
            if not name or '\\' in name or ':' in name or p.is_absolute() or any(x in {'', '.', '..'} for x in name.split('/')):
                raise ValueError(f'Недопустимый путь: {name}')
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError(f'Ссылка в архиве: {name}')
            if info.is_dir():
                continue
            if name.casefold() in seen:
                raise ValueError(f'Повтор пути: {name}')
            seen.add(name.casefold())
            if managed(name):
                target(name)
                result[name] = z.read(info)
            elif name not in PROTECTED and p.parts[0] not in MANAGED:
                raise ValueError(f'Неизвестный элемент архива: {name}')
    if 'main.py' not in result or not any(n.startswith('app/') for n in result):
        raise ValueError('Нужен полный архив проекта, не набор изменений')
    return result


def current():
    result = {}
    for item in sorted(MANAGED):
        p = target(item)
        for f in ([p] if p.is_file() else p.rglob('*') if p.is_dir() else []):
            name = f.relative_to(ROOT).as_posix()
            if managed(name):
                target(name)
                if f.is_file():
                    result[name] = f.read_bytes()
    return result


def write(name, data):
    p = target(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.replace(temp, p)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def merge(base, incoming, local):
    expected = dict(local)
    conflicts = []
    preserved = []
    missing = object()
    for name in sorted(base.keys() | incoming.keys() | local.keys()):
        b, n, l = (d.get(name, missing) for d in (base, incoming, local))
        if n == b:
            if l != b:
                preserved.append(name)
            continue
        if l == n:
            continue
        if l != b and PurePosixPath(name).suffix.lower() != ".json":
            conflicts.append(name)
            continue
        if n is missing:
            expected.pop(name, None)
        else:
            expected[name] = n
    return expected, conflicts, preserved


def choose(archives, prompt):
    choice = input(prompt).strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(archives):
        raise ValueError('Неверный номер архива')
    return archives[int(choice)-1]


def main():
    print(f'apply_refactoring.py v{SCRIPT_VERSION}')
    folder = ROOT / 'Refactoring'
    folder.mkdir(exist_ok=True)
    archives = sorted(folder.glob('*.zip'), key=lambda p: p.name)
    if len(archives) < 2:
        print(f'Поместите исходный и новый полные ZIP-снимки в {folder}')
        return
    for i, p in enumerate(archives, 1):
        print(f'{i}. {p.name}')
    base_path = choose(archives, 'Номер исходного архива (база рефакторинга): ')
    new_path = choose(archives, 'Номер нового архива: ')
    if base_path == new_path:
        raise ValueError('Выберите два разных архива')
    print(f'База: {base_path.name} -> Новый: {new_path.name}')
    base = snapshot(base_path)
    incoming = snapshot(new_path)
    old = current()
    new, conflicts, preserved = merge(base, incoming, old)
    print(f'Локальные изменения сохранены: {len(preserved)}')
    for name in preserved:
        print('  ', name)
    if conflicts:
        print('Конфликты (обновление полностью отменено):')
        for name in conflicts:
            print('  ', name)
        raise RuntimeError('Разрешите конфликты вручную перед повторным запуском')
    # Не допускаем неоднозначных переименований регистра и конфликтов файл/папка.
    folded = {}
    for name in set(old) | set(new) | set(base) | set(incoming):
        if name.casefold() in folded and folded[name.casefold()] != name:
            raise ValueError(f'Конфликт регистра: {name}')
        folded[name.casefold()] = name
    for name in new:
        p = target(name)
        if p.is_dir() or any(a.is_file() for a in p.parents if a != ROOT):
            raise ValueError(f'Конфликт файла и каталога: {name}')
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    changed = sorted(n for n in new.keys() & old.keys() if new[n] != old[n])
    for label, names in [('Добавить', added), ('Изменить', changed), ('Удалить', removed)]:
        print(f'\n{label}: {len(names)}')
        for name in names:
            print('  ', name)
    if not (added or removed or changed):
        print('Изменений нет.')
        return
    json_changes = [n for n in added + changed + removed if PurePosixPath(n).suffix.lower() == '.json']
    if json_changes:
        print('\nJSON изменены между архивами. Будут заменены или удалены только перечисленные файлы:')
        for name in json_changes:
            print('  ', name, '(удаление)' if name in removed else '(замена)' if name in changed else '(добавление)')
        print('Внимание: локальные данные в этих JSON будут заменены; резервная копия сохранит их.')
        if input('Разрешить эти изменения JSON? [yes/N]: ').strip().lower() != 'yes':
            print('Отменено. Файлы не изменены.')
            return
    if input('\nЗакройте приложение ComDebug. Применить изменения? [yes/N]: ').strip().lower() != 'yes':
        print('Отменено.')
        return
    if snapshot(base_path) != base or snapshot(new_path) != incoming:
        raise RuntimeError('Архивы изменились после сравнения')
    if current() != old:
        raise RuntimeError('Файлы изменились после сравнения. Повторите запуск.')
    backups = ROOT / 'Backups'
    backups.mkdir(exist_ok=True)
    backup = backups / f'ComDebug_before_refactoring_{datetime.now():%Y%m%d_%H%M%S_%f}.zip'
    with zipfile.ZipFile(backup, 'x', zipfile.ZIP_DEFLATED) as z:
        for name, data in old.items():
            z.writestr(name, data)
    print(f'Резервная копия: {backup}')
    touched = []
    try:
        for name in added + changed:
            write(name, new[name])
            touched.append(name)
        for name in removed:
            target(name).unlink()
            touched.append(name)
        if current() != new:
            raise RuntimeError('Итоговая проверка файлов не пройдена')
    except BaseException:
        for name in reversed(touched):
            try:
                if name in old:
                    write(name, old[name])
                else:
                    target(name).unlink(missing_ok=True)
            except Exception as e:
                print(f'Ошибка восстановления {name}: {e}')
        print(f'Обновление прервано. Резервная копия: {backup}')
        raise
    # Удаляем только опустевшие каталоги, где удалялись файлы.
    for name in removed:
        p = target(name).parent
        while p != ROOT:
            try:
                p.rmdir()
            except OSError:
                break
            p = p.parent
    print('Обновление успешно завершено.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'Ошибка: {exc}')
        raise SystemExit(1)
