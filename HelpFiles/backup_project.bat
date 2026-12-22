@echo off
chcp 65001 >nul
setlocal

:: Переходим в корень проекта (на уровень выше папки HelpFiles, где лежит bat-файл)
pushd "%~dp0.."

:: Папка для сохранения архивов
set "BACKUP_DIR=Backups"
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"

:: Выбираем интерпретатор Python (сначала проверяем виртуальное окружение проекта)
set "PYTHON_EXE=python"
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
if exist "venv\Scripts\python.exe" set "PYTHON_EXE=venv\Scripts\python.exe"

:: Обновляем structure.txt перед архивацией
if exist "HelpFiles\FolderStructureTree.py" (
    echo Обновление structure.txt...
    "%PYTHON_EXE%" "HelpFiles\FolderStructureTree.py"
    if %errorlevel% neq 0 (
        echo Ошибка при выполнении FolderStructureTree.py!
        popd
        pause
        exit /b 1
    )
) else (
    echo [Предупреждение] HelpFiles\FolderStructureTree.py не найден.
)

:: Получаем дату и время в формате ГГГГММДД_ЧЧММ
for /f "delims=" %%I in ('powershell -NoProfile -Command "Get-Date -Format 'yyyyMMdd_HHmm'"') do set "DT=%%I"

:: Путь и имя итогового архива
set "ARCHIVE_PATH=%BACKUP_DIR%\ComDebug_%DT%.zip"

:: Список элементов из корня, включая всю папку HelpFiles
set "ITEMS=app Config Structures ViewStructures ViewMappings HelpFiles main.py"

echo Создание архива "%ARCHIVE_PATH%"...

:: Архивируем выбранные элементы, исключая кэш Python
tar -a -c --exclude="__pycache__" --exclude="*.pyc" -f "%ARCHIVE_PATH%" %ITEMS%

if %errorlevel% equ 0 (
    echo Готово! Архив успешно создан: "%CD%\%ARCHIVE_PATH%"
) else (
    echo Ошибка при создании архива. Проверьте структуру папок.
)

popd
pause
