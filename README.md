# Fitness Club

Полная инструкция по запуску приложения и работе с SQL Server/Excel находится в
[backend/README.md](backend/README.md).

## Запуск приложения на Windows

Подготовьте окружение из корня репозитория и установите зависимости:

```powershell
Set-Location .\backend
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements-desktop.txt
```

Для локального запуска откройте `Start_Server.bat`: он автоматически создаст локальную
SQLite-базу и запустит API. Затем откройте `Start_Fitness_Club.bat`. Для первой учётной
записи администратора используйте `.\.venv\Scripts\python.exe .\bootstrap_admin.py`.
База хранится в `backend\fitness_club.sqlite3`, а секреты — в локальном `backend\.env`.

Соберите приложение, панель управления и ярлыки на рабочем столе из каталога `backend`:

```powershell
Set-Location .\backend
.\build_desktop.ps1
```

Ярлык **FORMA Fitness Club** запускает клиент. `Start_Server.bat` подготавливает локальную
SQLite-базу и запускает API; оставьте открытое окно сервера работающим. `Start_Fitness_Club.bat`
запускает клиент. SQLite не требует отдельной службы, пароля или установки SQL Server.
Инструкция по использованию SQL Server и импорту Excel остаётся в backend README.

## Материалы проекта

- [SQL-схема](create_database.sql) и [импорт Excel](import.py)
- [ER-диаграмма](er.drawio), [диаграмма базы данных](fitness_club.drawio) и [Use Case](Fitness_UseCase.drawio)
- [Backend и API](backend/)