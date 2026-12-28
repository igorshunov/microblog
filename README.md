# Microblog

[![Maintainability](https://qlty.sh/gh/igorshunov/projects/microblog/maintainability.svg)](https://qlty.sh/gh/igorshunov/projects/microblog)

Веб-приложение «Микроблог» на Flask: пользователи пишут короткие записи, подписываются друг на друга,
переписываются в личных сообщениях, ищут по записям и работают с сайтом через REST API; AI-агенты
(Claude Code, Claude Desktop и другие MCP-клиенты) пользуются сервисом через собственный MCP-сервер.

Учебный проект выполнен по [Flask Mega-Tutorial](https://blog.miguelgrinberg.com/post/the-flask-mega-tutorial-part-i-hello-world)
Мигеля Гринберга. Идея взята из каталога
[practical-tutorials/project-based-learning](https://github.com/practical-tutorials/project-based-learning).
Практика по ПМ.02 «Осуществление интеграции программных модулей» и ПМ.11 «Разработка, администрирование
и защита баз данных», специальность 09.02.07. Автор: Игорь Горшунов, группа 15.ИСиП.23.О-ЗФ.С.1.ХК.

* **Развёрнутый сайт:** <https://igorcollege1.vps.webdock.cloud>
* **Репозиторий:** <https://github.com/igorshunov/microblog>
* **MCP-сервер для AI-агентов:** `https://igorcollege1.vps.webdock.cloud/mcp` (см. «Как подключить AI-агента»)
* **Качество кода:** оценка сопровождаемости [Qlty](https://qlty.sh) (преемник Code Climate Quality) — **A** (бейдж вверху);
  локальный анализ `qlty smells --all` (конфигурация `.qlty/qlty.toml`) — 0 замечаний, `ruff check` — без ошибок.

### Тестовый аккаунт

Логин `demo`; пароль указан в отчёте по практике (раздел «Технический паспорт проекта») и в публичный
репозиторий не выкладывается.

Аккаунт создаёт команда `flask seed` вместе с четырьмя другими пользователями, записями, подписками и
сообщениями, чтобы сайт не был пустым. Это демонстрационные данные.

## Как сообщить о проблеме

Сайт не открывается, результат неверен, что-то непонятно или не хватает функции?
Напишите автору на <https://github.com/igorshunov/microblog/issues>. Если достаточно исправить ввод, продолжайте работу.
Если доступ закрыт и продолжить нельзя, сообщите об этом.

Поищите такую же проблему. Если её ещё нет, нажмите **New issue**. Обсуждение открыто всем.
Укажите примерное время и версию, если известна. Приведите вымышленный пример вроде «Поиск по слову “яблоко” не нашёл запись с этим словом».
Не отправляйте имена, пароли, токены, переписку, запросы, снимки экрана или файлы.

Номер рядом с заголовком подтверждает запись. Автор ответит в том же обсуждении.
Если связь оборвалась, проверьте список перед повтором. Без GitHub ответьте на сообщение с проектом
или оставьте комментарий к учебной работе. Ответ придёт тем же путём.

## Демонстрация

![Демо: вход, запись, поиск, подписка, личное сообщение, доступ для AI-агентов](docs/demo.gif)

Видео в лучшем качестве: [docs/demo.mp4](docs/demo.mp4) (40 с). Скриншоты — в [docs/screenshots](docs/screenshots).

## Возможности

* Регистрация, вход и выход; пароли хранятся в виде хешей (scrypt), формы защищены CSRF-токеном.
* Восстановление пароля по почте: подписанная одноразовая ссылка со сроком действия. Без настроенной почты
  письмо выводится в консоль.
* Профиль: аватар из Gravatar, поле «О себе», время последнего визита, редактирование.
* Записи до 280 символов, главная лента (свои записи и записи тех, на кого подписан), страница «Обзор»,
  постраничный вывод.
* Подписки и отписки (связь «многие ко многим» пользователя с самим собой).
* Личные сообщения и счётчик непрочитанных в меню; число обновляется без перезагрузки страницы.
* Поиск по записям — отдельный подключаемый модуль `app/search.py`: в PostgreSQL полнотекстовый
  (`to_tsvector` / `plainto_tsquery`, GIN-индекс, учёт словоформ), в SQLite — `ILIKE`-запасной вариант.
  Заменяет Elasticsearch из оригинального туториала.
* REST API `/api`: токен по HTTP Basic, дальше `Authorization: Bearer`; пользователи, подписчики, подписки,
  записи, ленты, поиск, личные сообщения, JSON-ошибки. В базе хранится только хеш токена.
* **MCP-сервер для AI-агентов** (`mcp_server/`): отдельный процесс на официальном MCP SDK, транспорт
  Streamable HTTP по адресу `/mcp`, 12 инструментов (лента, поиск, профили, публикация, подписки, сообщения),
  ресурс и подсказка. С REST API связан только по HTTP, токен пользователя пересылается в каждом запросе.
  Токен создаётся и отзывается на странице «Редактировать профиль» (раздел «Доступ для AI-агентов (MCP)»).
  Подробности: [docs/mcp.md](docs/mcp.md).
* Интерфейс на русском языке по умолчанию, английский переключается кнопками RU / EN (Flask-Babel).
* Собственные страницы 404 / 403 / 500, журнал с ротацией файлов, команда `flask seed`, проверка `GET /healthz`.

От оригинала отличаются: русская локализация, поиск на PostgreSQL вместо Elasticsearch, хеширование API-токенов,
одноразовые ссылки сброса пароля, развёртывание в Docker, демонстрационные данные. Не реализованы фоновые
задачи Redis/RQ (экспорт записей) и перевод записей внешним сервисом.

## Стек

| Слой | Технологии |
|---|---|
| Frontend | Jinja2, Bootstrap 5 (CDN), немного JavaScript для счётчика сообщений |
| Backend | Python 3.12, Flask 3, SQLAlchemy 2 (Flask-SQLAlchemy), Flask-Migrate (Alembic), Flask-Login, Flask-WTF, Flask-Mail, Flask-Babel, Flask-HTTPAuth, gunicorn |
| MCP-сервер | MCP Python SDK (`mcp` 2.x, Streamable HTTP), httpx, uvicorn / Starlette |
| База данных | PostgreSQL 16 (psycopg 3); SQLite для разработки и тестов |
| Инструменты | uv, pytest, ruff, Qlty, Docker, Docker Compose |

## Структура

```
microblog.py            точка входа (flask run, gunicorn microblog:app)
config.py               настройки из переменных окружения
app/                    приложение: auth, main, api, errors, models.py, search.py, email.py, ...
  templates/ static/ translations/ru/
mcp_server/             MCP-сервер для AI-агентов (отдельный процесс, ходит только в REST API)
migrations/             миграции Alembic (0001-0006)
tests/                  pytest
docs/                   er.md, schema.sql, db-admin.md, roles.sql, architecture.md, mcp.md
scripts/                backup.sh, restore.sh, export_schema.py, mcp_client_check.py
Dockerfile docker-compose.yml boot.sh .env.example
```

## Запуск локально (uv)

Нужны [uv](https://docs.astral.sh/uv/) и Python 3.12 (`uv python install 3.12`).

```bash
uv sync                    # зависимости в .venv
cp .env.example .env       # при желании отредактировать; по умолчанию SQLite app.db
uv run flask db upgrade    # создать таблицы
uv run flask seed          # демо-пользователь; пароль будет напечатан
uv run flask run           # http://127.0.0.1:5000
```

`flask seed` читает `DEMO_USER` и `DEMO_PASSWORD` из окружения. Если пароль не задан, он генерируется и
печатается один раз. Команду можно запускать повторно: существующие данные не меняются.

## Запуск в Docker

```bash
cp .env.example .env
#   заполнить SECRET_KEY (python -c "import secrets; print(secrets.token_hex(32))")
#   и POSTGRES_PASSWORD (только буквы и цифры); SEED_ON_START=1 создаст демо-данные
docker compose up -d --build
docker compose logs web      # там же будет пароль демо-пользователя, если он сгенерирован
```

Сервисы: `web` (Flask + gunicorn, порт `127.0.0.1:8100` → 8000 контейнера), `mcp` (MCP-сервер, тот же образ,
порт `127.0.0.1:8200`, ходит в `http://web:8000/api`) и `db` (PostgreSQL 16, том
`pgdata`, healthcheck `pg_isready`). `boot.sh` при старте выполняет `flask db upgrade`, затем запускает
gunicorn. Порт привязан к 127.0.0.1: наружу приложение публикуется через обратный прокси (nginx, Caddy)
с HTTPS; в этом случае в `.env` стоят `SESSION_COOKIE_SECURE=1` и `TRUSTED_HOSTS=ваш.домен` (ссылки сброса
пароля строятся по адресу запроса, поэтому подменённый заголовок Host должен отклоняться). Обратный прокси
направляет `/mcp` на порт 8200, а всё остальное на 8100 (пример для Caddy — в [docs/mcp.md](docs/mcp.md)). В режиме `APP_ENV=production` без
`SECRET_KEY` приложение не запускается.

Резервная копия базы: `./scripts/backup.sh` (файл `backups/microblog_ДАТА.sql.gz`), восстановление:
`./scripts/restore.sh файл`. Подробности — в [docs/db-admin.md](docs/db-admin.md).

## Тесты и качество кода

```bash
uv run pytest -q                     # все тесты, SQLite в памяти
uv run pytest --cov=app --cov=mcp_server   # покрытие
uv run ruff check . && uv run ruff format --check .
uv run python scripts/export_schema.py --check    # docs/schema.sql соответствует моделям
```

## REST API

В заголовке `Link` с отношением `help` указан адрес для замечаний. При внутренней ошибке сохраните номер `X-Request-ID`, если он есть. В обращении достаточно этого номера и времени. Содержимое запроса и заголовки авторизации оставьте у себя.

```bash
# получить токен (HTTP Basic), он действует час
curl -u demo:ПАРОЛЬ -X POST http://127.0.0.1:5000/api/tokens

TOKEN=...   # значение поля "token"
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:5000/api/users
curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"body": "Запись через API"}' http://127.0.0.1:5000/api/posts
curl -H "Authorization: Bearer $TOKEN" -X DELETE http://127.0.0.1:5000/api/tokens   # отозвать токен
```

| Метод и путь | Назначение |
|---|---|
| `POST /api/users` | регистрация (без токена) |
| `POST /api/tokens`, `DELETE /api/tokens` | выдать токен (Basic) / отозвать (Bearer) |
| `GET /api/users`, `GET /api/users/<id>`, `PUT /api/users/<id>` | список, профиль, изменение своего профиля |
| `GET /api/users/<id>/followers`, `/following`, `/posts` | подписчики, подписки, записи пользователя |
| `GET /api/posts`, `GET /api/posts/<id>`, `POST /api/posts`, `DELETE /api/posts/<id>` | записи |
| `GET /api/feed` | лента: свои записи и записи тех, на кого подписан |
| `GET /api/me`, `GET /api/users/by-username/<имя>` | текущий пользователь; профиль по имени |
| `POST /api/users/<id>/follow`, `DELETE /api/users/<id>/follow` | подписаться / отписаться |
| `GET /api/search/posts?q=` | поиск записей |
| `GET /api/messages`, `POST /api/users/<id>/messages` | входящие сообщения; отправить сообщение |

Списки постраничные: `?page=` и `?per_page=` (не более 100), в ответе блоки `_meta` и `_links`.
Ошибки приходят в JSON: `{"error": "Not Found", "message": "..."}`.

## Как подключить AI-агента

MCP-сервер даёт AI-агенту 12 инструментов: `whoami`, `get_feed`, `explore`, `search_posts`, `get_user`,
`list_followers`, `list_following`, `list_messages`, `create_post`, `follow`, `unfollow`, `send_message`.
Агент действует от имени пользователя, чей токен ему выдан.

1. Войдите на сайт и откройте **Профиль → Редактировать профиль → «Доступ для AI-агентов (MCP)»**, нажмите
   «Создать токен доступа». Токен показывается один раз; рядом готовые настройки с подставленным токеном.
2. Подключите клиента:

```bash
# Claude Code
claude mcp add --transport http microblog https://igorcollege1.vps.webdock.cloud/mcp \
  --header "Authorization: Bearer <ТОКЕН>"
```

```json
{
  "mcpServers": {
    "microblog": {
      "type": "http",
      "url": "https://igorcollege1.vps.webdock.cloud/mcp",
      "headers": { "Authorization": "Bearer <ТОКЕН>" }
    }
  }
}
```

Конфигурация для Claude Desktop (через `mcp-remote`), Python-клиент, развёртывание, переменные окружения и
замечания по безопасности — в [docs/mcp.md](docs/mcp.md). Локально: `uv run flask run`, затем
`uv run python -m mcp_server` (адрес `http://127.0.0.1:8200/mcp`); проверка реальным клиентом —
`uv run python scripts/mcp_client_check.py http://127.0.0.1:8200/mcp --token-file токен.txt`.

## База данных

* [docs/er.md](docs/er.md) — ER-диаграмма (Mermaid), описание таблиц, нормализация до 3НФ, ограничения и индексы.
* [docs/schema.sql](docs/schema.sql) — DDL для PostgreSQL, сгенерированный из моделей.
* [docs/roles.sql](docs/roles.sql) и [docs/db-admin.md](docs/db-admin.md) — пользователи и права, настройка,
  резервное копирование, контроль целостности.
* Схема создаётся миграциями: `uv run flask db upgrade`; новая миграция —
  `uv run flask db migrate -m "описание"`.

Таблицы: `users`, `posts`, `followers`, `messages`, `notifications`.

## Локализация

```bash
uv run pybabel extract -F babel.cfg -k _l -o messages.pot .
uv run pybabel update --no-fuzzy-matching -i messages.pot -d app/translations
# перевести новые строки в app/translations/ru/LC_MESSAGES/messages.po
uv run pybabel compile -d app/translations
```

## Где что находится

| Функция | Код | URL |
|---|---|---|
| Регистрация, вход, выход | `app/auth/routes.py`, `forms.py` | `/auth/register`, `/auth/login`, `POST /auth/logout` |
| Сброс пароля по почте | `app/auth/routes.py`, `app/auth/email.py`, `app/email.py`, `app/tokens.py` | `/auth/reset_password_request`, `/auth/reset_password/<token>` |
| Профиль, Gravatar, «О себе», last_seen | `app/main/routes.py`, `app/models.py` | `/user/<имя>`, `/edit_profile` |
| Записи, лента, обзор, пагинация | `app/main/routes.py`, `app/utils.py` | `/`, `/index`, `/explore`, `?page=` |
| Подписки | `app/models.py` (`followers`), `app/main/routes.py` | `POST /follow/<имя>`, `POST /unfollow/<имя>` |
| Личные сообщения, счётчик | `app/main/messages.py`, `app/static/notifications.js` | `/send_message/<имя>`, `/messages`, `/notifications` |
| Поиск | `app/search.py`, `app/main/routes.py` | `/search?q=` |
| REST API | `app/api/` | `/api/...` |
| Страницы ошибок, журнал | `app/errors/`, `app/log.py` | любой несуществующий адрес; `logs/microblog.log` |
| Демо-данные | `app/cli.py` | `flask seed` |
| Язык интерфейса | `app/i18n.py`, `app/translations/` | `/language/ru`, `/language/en` |
| Токен для AI-агента (создать, отозвать) | `app/main/agent_access.py`, `app/templates/_agent_access.html` | `/edit_profile`, `POST /agent_token`, `POST /agent_token/revoke` |
| MCP-сервер | `mcp_server/` | `/mcp` (порт 8200), `/healthz` |

Архитектура и интеграции модулей описаны в [docs/architecture.md](docs/architecture.md).
