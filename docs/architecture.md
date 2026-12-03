# Архитектура и взаимодействие модулей

Материал для ПМ.02 «Осуществление интеграции программных модулей».

## Компоненты

```mermaid
flowchart LR
    Browser["Браузер<br/>Jinja2 + Bootstrap 5 (CDN)"] -->|HTTP, формы, CSRF| Web
    Client["API-клиент<br/>curl / скрипт"] -->|"/api, Basic → Bearer"| Web
    Agent["AI-агент<br/>Claude Code / Claude Desktop"] -->|"/mcp, Streamable HTTP, Bearer"| MCP
    MCP["MCP-сервер<br/>mcp_server/, отдельный процесс"] -->|"HTTP /api, тот же Bearer, httpx"| Web
    subgraph Web["Flask-приложение (gunicorn)"]
        main[main] --- auth[auth]
        auth --- api[api]
        main --- errors[errors]
        main --> search[search.py]
        auth --> email[email.py]
        main --> models[models.py]
        api --> models
        auth --> models
        search --> models
    end
    models -->|SQLAlchemy ORM| DB[(PostgreSQL 16)]
    email -->|SMTP, Flask-Mail| SMTP[(почтовый сервер)]
    Web -->|аватары| Gravatar[Gravatar]
    Web --> Logs[["logs/microblog.log<br/>RotatingFileHandler"]]
    Alembic["Alembic<br/>(flask db upgrade)"] --> DB
```

## Модули и их ответственность

| Модуль | Ответственность | Зависит от |
|---|---|---|
| `app/__init__.py` | фабрика приложения `create_app`: конфигурация, расширения, blueprint'ы | `config.py`, `extensions.py` |
| `config.py` | настройки из переменных окружения; классы Development / Production / Testing | — |
| `app/extensions.py` | экземпляры расширений (SQLAlchemy, Migrate, LoginManager, Babel, Mail, CSRFProtect) | — |
| `app/models.py` | таблицы и бизнес-логика пользователя (подписки, лента, сообщения); токены вынесены в `app/tokens.py` | `extensions` |
| `app/auth` | регистрация, вход, выход, сброс пароля | `models`, `email` |
| `app/main` | лента, профиль, подписки, сообщения, поиск, уведомления | `models`, `search`, `utils` |
| `app/api` | REST API, аутентификация по токену, сериализация, валидация | `models` |
| `app/errors` | страницы 400/403/404/500 и JSON-ошибки | `api.errors` |
| `app/search.py` | подключаемый поиск: PostgreSQL FTS или `LIKE` | `models` |
| `app/email.py` | отправка писем (в фоне) или запись в журнал без `MAIL_SERVER` | `extensions` |
| `app/i18n.py`, `translations/` | выбор языка (по умолчанию ru), каталоги переводов | `extensions` |
| `app/log.py`, `app/security.py` | логирование с ротацией; заголовки безопасности, поддержка прокси | — |
| `app/cli.py` | команда `flask seed` | `models` |
| `app/main/agent_access.py` | раздел «Доступ для AI-агентов (MCP)»: выпуск, однократный показ и отзыв токена | `models`, `tokens` |
| `mcp_server/` | MCP-сервер для AI-агентов: инструменты, ресурс, подсказка; отдельный процесс | только REST API `/api` по HTTP |

Контракты между модулями простые: blueprint'ы не импортируют друг друга (кроме `errors` → `api.errors`
ради единого формата JSON-ошибки); вся работа с данными идёт через модели; поиск скрыт за интерфейсом
`posts_query(text)`, и добавить ещё одну СУБД можно, зарегистрировав класс в `BACKENDS`.

`mcp_server/` — самый «внешний» модуль: он не импортирует `app/` и не обращается к базе данных. Его единственный
контракт с остальной системой — REST API (`app/api/`): MCP-инструмент превращается в HTTP-запрос, а токен
пользователя пересылается из заголовка запроса MCP в заголовок запроса к REST API. Поэтому изменение формата
REST API ломает тесты `tests/test_mcp_tools.py`, а замена Flask на другой бэкенд с тем же API не требует правок
в `mcp_server/`. Подробности — в [mcp.md](mcp.md).

## Сторонние компоненты и интеграции

| Что | Зачем | Где |
|---|---|---|
| Flask-SQLAlchemy / SQLAlchemy 2 | ORM, параметризованные запросы | `models.py`, весь код |
| Flask-Migrate / Alembic | версионирование схемы БД | `migrations/` |
| Flask-Login | сессии пользователей | `auth/` |
| Flask-WTF / WTForms | формы и CSRF-защита | `*/forms.py`, `extensions.py` |
| Flask-Mail + SMTP | письма для сброса пароля | `email.py` |
| Flask-Babel | локализация интерфейса, форматы дат | `i18n.py`, `translations/` |
| Flask-HTTPAuth | Basic и Bearer аутентификация API | `api/auth.py` |
| MCP Python SDK (`mcp`) | протокол MCP: описание инструментов, Streamable HTTP, JSON Schema параметров | `mcp_server/server.py` |
| httpx | асинхронные запросы MCP-сервера к REST API | `mcp_server/api.py` |
| uvicorn / Starlette | ASGI-сервер и приложение MCP (приходят вместе с `mcp`) | `python -m mcp_server` |
| PyJWT | подписанные одноразовые ссылки для сброса пароля | `tokens.py` |
| psycopg 3 | драйвер PostgreSQL | `DATABASE_URL=postgresql+psycopg://…` |
| gunicorn | WSGI-сервер в контейнере | `boot.sh` |
| Gravatar | аватары по MD5 адреса почты | `User.avatar()` |
| Bootstrap 5 (CDN) | оформление | `templates/base.html` |

## Жизненный цикл запроса

1. gunicorn передаёт запрос приложению; `ProxyFix` (если включён) доверяет `X-Forwarded-*` от обратного прокси.
2. `before_app_request` обновляет `last_seen`; Flask-Login поднимает пользователя из сессии.
3. Маршрут blueprint'а проверяет форму (WTForms + CSRF), работает через модели и рендерит шаблон Jinja2.
4. `after_request` добавляет заголовки безопасности. Ошибка → обработчик из `app/errors` (HTML или JSON,
   `db.session.rollback()` для 500).

## Жизненный цикл вызова MCP

1. Агент отправляет `POST /mcp` (JSON-RPC `tools/call`) с заголовком `Authorization: Bearer <токен>`;
   Caddy передаёт запрос на `127.0.0.1:8200`.
2. MCP-сервер (без сессий, `stateless_http`) проверяет Host, разбирает JSON-RPC, проверяет аргументы по
   JSON Schema и вызывает инструмент; тот берёт токен из заголовков именно этого запроса.
3. Клиент `mcp_server/api.py` отправляет запрос в REST API (`http://web:8000/api/...`) с тем же токеном.
4. REST API проверяет токен (SHA-256 в базе, срок действия), выполняет действие через модели и отвечает JSON.
5. MCP-сервер упрощает ответ (`shape.py`) и возвращает его агенту; ошибка REST API превращается в результат
   инструмента с `isError=true` и понятным сообщением.

## Отладка

* Журнал `logs/microblog.log` (ротация: 1 МБ × 10 файлов) и консоль; уровень — `LOG_LEVEL`.
  Неудачные попытки входа пишутся с уровнем WARNING, необработанные исключения — со стеком.
* Без `MAIL_SERVER` письма не отправляются, а выводятся в журнал: ссылку сброса пароля видно в консоли.
* `flask shell`, `flask routes`, `flask db current / history`, `GET /healthz` для проверки связи с БД.
* При ошибках в боевом режиме и заданных `MAIL_SERVER` + `ADMINS` отчёт уходит на почту (`SMTPHandler`).

## Тестирование

`uv run pytest` — более 230 тестов на SQLite в памяти (`TestingConfig`), каждый тест получает чистую БД.

| Файл | Что проверяет |
|---|---|
| `tests/test_models.py` | хеши паролей, Gravatar, подписки, лента, ограничения БД, каскадное удаление, сообщения, токены |
| `tests/test_auth.py` | регистрация, вход/выход, открытый редирект, сброс пароля, CSRF |
| `tests/test_main.py` | записи, профили, подписки, пагинация, поиск, сообщения, смена языка, страницы ошибок |
| `tests/test_api.py` | токены, пользователи, записи, права доступа, валидация, формат ошибок |
| `tests/test_api_social.py` | `/api/me`, поиск по имени, подписки, поиск записей, сообщения |
| `tests/test_mcp_tools.py` | все инструменты MCP через настоящий протокол: клиент MCP → ASGI → REST-клиент → Flask |
| `tests/test_mcp_units.py` | настройки MCP-сервера, разбор заголовка, ошибки клиента REST API |
| `tests/test_agent_access.py` | раздел токена на странице профиля: создание, показ один раз, отзыв, CSRF, русский язык |
| `tests/test_search.py` | выбор бэкенда поиска, SQL для PostgreSQL, защита от инъекций |
| `tests/test_infrastructure.py` | почта, ротация логов, прокси |
| `tests/test_cli_and_config.py` | `flask seed`, конфигурация |
| `tests/test_schema_export.py` | `docs/schema.sql` соответствует моделям |

## Стандарты кода

* `ruff` (правила E, F, W, I, B, UP, C90, SIM, N; длина строки 100; сложность функции ≤ 8):
  `uv run ruff check .` и `uv run ruff format .`.
* Короткие функции и модули приложения (файлы до 250 строк, функции до 25 строк; в app/ и mcp_server/ самая длинная функция — 22 строки), анализ качества — Qlty (`.qlty/qlty.toml`, преемник Code Climate).
* Зависимости закреплены в `uv.lock`; `requirements.txt` для Docker выгружается командой
  `uv export --no-dev --no-hashes --no-emit-project -o requirements.txt`.
* Сообщения коммитов — на английском, в повелительном наклонении, один смысловой шаг на коммит.
