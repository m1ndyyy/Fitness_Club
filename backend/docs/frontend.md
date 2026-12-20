# Подключение frontend к Fitness Club

## Локальный запуск

1. Выполните [установку и запуск backend](../README.md). Запускайте один процесс Uvicorn.
2. Откройте панель по адресу `http://127.0.0.1:8000/`. Статика и REST API обслуживаются одним FastAPI-процессом; frontend использует относительный `/api/v1`.
3. Ключ подписи JWT и адрес БД остаются на сервере. Для входа нужен существующий пользователь с Argon2-хешем. Без настроенной БД запросы данных вернут 503.
4. При необходимости откройте [Swagger UI](http://127.0.0.1:8000/docs) или [OpenAPI](http://127.0.0.1:8000/openapi.json).
5. Проверьте GET /api/v1/health. Ожидается 200 и `{"status":"ok"}`.

Панель не требует Node.js или отдельного dev-сервера. Для отдельного внешнего frontend добавьте его origin в CORS.

## CORS

При обслуживании панели самим backend CORS не нужен. Desktop-клиент обслуживает локальный
интерфейс с `http://127.0.0.1:8766` и обращается к API на `http://127.0.0.1:8765`;
этот origin всегда разрешён для CORS. По умолчанию также разрешены `localhost` и
`127.0.0.1` на портах 5173 и 3000 для внешнего локального frontend.
Для другого адреса замените список в backend/.env и перезапустите сервер. Пример для локального предпросмотра

```dotenv
CORS_ORIGINS=["http://localhost:4173","http://localhost:5173"]
```

Укажите точные адреса страниц frontend со схемой и портом, без пути. Пустой массив запрещает межсайтовое чтение. В развёрнутом приложении используйте HTTPS и только свои адреса.
Браузер сам отправляет OPTIONS. При отказе CORS JavaScript обычно получает сетевую ошибку. Проверьте Origin и ответ OPTIONS во вкладке Network. CORS не заменяет проверку роли.

## Пример клиента на JavaScript

```js
const base = "http://127.0.0.1:8000/api/v1";
let token = null;

async function api(path, { method = "GET", data, key, auth = true } = {}) {
  const headers = {};
  if (data !== undefined) headers["Content-Type"] = "application/json";
  if (key) headers["Idempotency-Key"] = key;
  if (auth && token) headers.Authorization = "Bearer " + token;
  const response = await fetch(base + path, {
    method, headers, credentials: "omit", body: JSON.stringify(data)
  });
  if (response.status === 204) return null;
  const result = await response.json();
  if (!response.ok) {
    if (auth && response.status === 401) token = null;
    throw Object.assign(new Error(result.detail), {
      status: response.status, errors: result.errors ?? []
    });
  }
  return result;
}

async function login(email, password) {
  const session = await api("/auth/login", {
    method: "POST", data: { email, password }, auth: false
  });
  token = session.access_token;
  return api("/me");
}

async function logout() {
  try {
    if (token) await api("/auth/logout", { method: "POST" });
  } finally {
    token = null;
  }
}
```

Пример хранит токен в памяти. Панель также не сохраняет его в постоянном хранилище браузера. После перезагрузки страницы нужно войти заново.
Успешный выход возвращает 204 и отзывает текущий JWT. Повторный выход с тем же JWT возвращает 401.
Если сеть недоступна, локальный выход не подтверждает серверный отзыв.
Сервер хранит отзывы токенов до их истечения в памяти процесса. Перезапуск, включая автоматическую перезагрузку в режиме разработки, завершает все сессии. Для нескольких процессов требуется общее хранилище.

## Данные и права

| Экран | Запросы и особенности |
| --- | --- |
| Расписание | GET /sessions?limit=20&offset=0 возвращает items и total. Для карточки используйте GET /sessions/{id}. starts_at содержит смещение UTC. |
| Каталоги | GET /trainers, /halls, /class-types, /memberships возвращают массивы. Цена передаётся строкой. |
| Профиль | GET /me возвращает роль client, trainer, manager или admin. PATCH /me обновляет контакты и пароль. Решение о доступе принимает сервер. |
| Клиент | POST /me/memberships с membership_id, затем POST /me/bookings с session_id и client_membership_id. После отмены через DELETE /me/bookings/{booking_id} обновите баланс и расписание. |
| Сотрудник | GET /staff/dashboard, /staff/clients, /staff/trainers, /staff/visits и /staff/payments. У менеджера и администратора полномочия определяются сервером. |
| Тренер | GET /trainer/schedule и /trainer/clients возвращают только собственные занятия и клиентов из записей на них. |
| Администратор | /admin/*, включая CRUD учётных записей в /admin/users; см. [поля создания](../README.md#администрирование). Для занятия start_at задаётся в местном времени клуба без смещения. |

Назначение тарифа сотрудником через POST /staff/clients/{id}/memberships атомарно создаёт абонемент и платёж в PAYMENT. POST /staff/payments фиксирует ручную оплату существующего абонемента (наличные, карта или перевод); внешнего платёжного шлюза в проекте нет.

Для покупки создайте ключ через crypto.randomUUID() один раз на действие пользователя.
Передайте его как key в api и повторно используйте после сетевого сбоя. Для новой покупки создайте другой ключ.
Защита от повтора ограничена памятью процесса. Подробности в [описании покупки](../README.md#покупка-абонемента-и-запись).

## Обработка ошибок

Ответ API содержит строку detail. Для 422 дополнительно передаётся список errors. Пример

```json
{"detail":"Проверьте параметры запроса","errors":[{"loc":["body","email"],"type":"missing"}]}
```

| HTTP | Действие интерфейса |
| --- | --- |
| 401 | При входе показать ошибку данных. Для защищённого запроса очистить сессию и предложить вход. |
| 403 | Показать сообщение об отсутствии прав, сохранить токен. |
| 404 | Обновить список или закрыть недоступную карточку. |
| 405 | Проверить метод запроса по заголовку Allow. |
| 409 | Показать detail и обновить данные перед повтором. |
| 422 | Подсветить поле по loc, если оно указано. Не привязывать логику к тексту сообщения. |
| 500, 503 | Показать ошибку сервера. Не повторять изменяющие запросы автоматически. |

## Поля после подключения SQL Server

- В ответах профиля и тренера name соответствует USERS.full_name. У тренера доступны specialization и experience_years.
- У занятия есть description и photo_url. Вместимость задаётся в зале. При создании занятия поле capacity не передаётся.
- У записи status равен confirmed или cancelled. Для посещаемости используйте attendance со значениями pending, attended, no_show или not_applicable. В marked_by возвращается идентификатор менеджера.
- PUT /bookings/{booking_id}/attendance?outcome=no_show отмечает неявку. Для посещения передайте attended или опустите параметр.
- При повторной записи после отмены booking_id сохраняется. Обновляйте строку по идентификатору.
