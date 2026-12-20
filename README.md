# Fitness Club

Полная инструкция по установке, подключению SQL Server, импорту существующих Excel-данных,
миграции схемы и первому входу находится в [backend/README.md](backend/README.md).

## Запуск приложения на Windows

Сначала подготовьте окружение из корня репозитория и установите зависимости:

```powershell
Set-Location .\backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements-desktop.txt
```

Для работы с исходной базой настройте установленный SQL Server и `DATABASE_URL` по
[инструкции SQL Server и Excel](backend/README.md#sql-server-и-excel). После подключения
создайте администратора командой `.\.venv\Scripts\python.exe .\bootstrap_admin.py`.

Соберите приложение, панель управления и ярлыки на рабочем столе из каталога `backend`:

```powershell
Set-Location .\backend
.\build_desktop.ps1
```

Ярлык **FORMA Fitness Club** запускает клиент. Ярлык **FORMA Server Control** открывает
отдельную панель управления SQL Server и API. Нажмите **«Запустить БД и API»** один раз,
а затем откройте клиент; **«Остановить API и БД»** выключит их в правильном порядке.
Клиент открывается и без сервисов, но вход блокируется до подключения к БД. В панели нет
отдельного управления БД и API. [Start_Server.bat](Start_Server.bat) также открывает её с
запросом UAC. По умолчанию используется
`MSSQL$SQLEXPRESS`; другое имя задаётся переменной среды
`FORMA_SQL_SERVER_SERVICE`. Сборка не включает базу данных; на компьютере должны быть
установлены SQL Server Express и ODBC Driver 18. Панель показывает фактическое состояние
службы и не меняет её автозапуск Windows.

## Материалы проекта

- [SQL-схема](create_database.sql) и [импорт Excel](import.py)
- [ER-диаграмма](er.drawio), [диаграмма базы данных](fitness_club.drawio) и [Use Case](Fitness_UseCase.drawio)
- [Backend и API](backend/)