# Фитнес-клуб: расписание и абонементы

<img width="432" height="361" alt="image" src="https://github.com/user-attachments/assets/5067e643-7f4c-4ec6-b7af-a996482119ac" />


## Запуск
Windows: дважды щёлкнуть `start.bat` (нужен Python 3.12+, при первом запуске интернет).
## Пароли
Администратор: igor.belov@clubfit.ru / Admin2026!
Менеджер: elena.sokolova@clubfit.ru / Manager2026!

## Структура
- `frontend/` — интерфейс (HTML, CSS, JS)
- `backend/` — REST API, десктоп-клиент, тесты
- `database/` — схема SQLite, скрипт импорта, файлы заказчика (`data/`)
- `docs/` — диаграммы и описания

База создаётся в `backend/fitness_club.sqlite3`. Описание API: http://127.0.0.1:8765/docs при запущенном приложении.
Хэши паролей заказчика переносятся без изменений; пароль администратора задаётся при первом запуске.
