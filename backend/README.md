# Fitness Club API

Серверная часть учебного проекта на Python 3.12 и FastAPI. Версия API 0.1.0.
Подключение к БД и драйверы пока не нужны.

## Установка в Windows PowerShell

Начните в корне репозитория. Все последующие команды выполняйте из backend.
Активация окружения не требуется.

```powershell
Set-Location .\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) {
    .\.venv\Scripts\python.exe -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))" | Set-Content .env -Encoding ascii
}
```

## Настройка

Примеры параметров находятся в `.env.example`. Добавляйте настройки в локальный
`.env`. Переменные окружения имеют приоритет.

| Параметр | Назначение | По умолчанию |
| --- | --- | --- |
| APP_NAME | Название API | Fitness Club API |
| DEBUG | Режим отладки | false |
| DATABASE_URL | Необязательный адрес БД | не задан |
| SECRET_KEY | Случайный ключ подписи JWT от 32 символов | обязателен |
| ACCESS_TOKEN_EXPIRE_MINUTES | Срок действия JWT в минутах | 30 |

Не публикуйте ключ и файл `.env`. Токены подписываются HS256 и содержат
идентификатор пользователя `sub`, время выпуска `iat` и срок действия `exp`.

## Запуск

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

- [Swagger UI](http://127.0.0.1:8000/docs)
- [ReDoc](http://127.0.0.1:8000/redoc)
- [Схема OpenAPI](http://127.0.0.1:8000/openapi.json)

Запрос `GET /api/v1/health` проверяет доступность сервера без обращения к БД.
При успехе сервер возвращает HTTP 200 и `{"status":"ok"}`.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

## Тесты

Остановите сервер сочетанием Ctrl+C или откройте второе окно PowerShell в backend.
Тесты используют локальные настройки и запускаются без отдельного сервера.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
