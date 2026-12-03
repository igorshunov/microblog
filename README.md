# Microblog

[![Maintainability](https://api.codeclimate.com/v1/badges/CODECLIMATE_ID/maintainability)](https://codeclimate.com/github/GITHUB_USER/microblog/maintainability)

Веб-приложение «Микроблог» на Flask: пользователи пишут короткие записи, подписываются друг на друга,
переписываются в личных сообщениях, ищут по записям и работают с сайтом через REST API.

Учебный проект выполнен по [Flask Mega-Tutorial](https://blog.miguelgrinberg.com/post/the-flask-mega-tutorial-part-i-hello-world)
Мигеля Гринберга. Идея взята из каталога
[practical-tutorials/project-based-learning](https://github.com/practical-tutorials/project-based-learning).
Практика по ПМ.02 «Интеграция программных модулей» и ПМ.11 «Проектирование, администрирование и защита
баз данных», специальность 09.02.07. Автор: Игорь Горшунов, группа 15.ИСиП.23.О-ЗФ.С.1.ХК.

* **Развёрнутый сайт:** `DEPLOY_URL` (подставить адрес после развёртывания)
* **Code Climate:** бейдж выше (подставить `CODECLIMATE_ID` и `GITHUB_USER` после подключения репозитория)

### Тестовый аккаунт

| Логин | Пароль |
|---|---|
| `DEMO_USER` (по умолчанию `demo`) | `DEMO_PASSWORD` (подставить после развёртывания) |

Аккаунт создаёт команда `flask seed` вместе с четырьмя другими пользователями, записями, подписками и
сообщениями, чтобы сайт не был пустым. Это демонстрационные данные.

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
* REST API `/api`: токен по HTTP Basic, дальше `Authorization: Bearer`; пользователи, подписчики, записи,
  ленты, JSON-ошибки. В базе хранится только хеш токена.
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
| База данных | PostgreSQL 16 (psycopg 3); SQLite для разработки и тестов |
| Инструменты | uv, pytest, ruff, Docker, Docker Compose, Code Climate |

## Структура

```
microblog.py            точка входа (flask run, gunicorn microblog:app)
config.py               настройки из переменных окружения
app/                    приложение: auth, main, api, errors, models.py, search.py, email.py, ...
  templates/ static/ translations/ru/
migrations/             миграции Alembic (0001-0006)
tests/                  pytest
docs/                   er.md, schema.sql, db-admin.md, roles.sql, architecture.md
scripts/                backup.sh, restore.sh, export_schema.py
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

Сервисы: `web` (Flask + gunicorn, порт `127.0.0.1:8100` → 8000 контейнера) и `db` (PostgreSQL 16, том
`pgdata`, healthcheck `pg_isready`). `boot.sh` при старте выполняет `flask db upgrade`, затем запускает
gunicorn. Порт привязан к 127.0.0.1: наружу приложение публикуется через обратный прокси (nginx, Caddy)
с HTTPS; в этом случае в `.env` стоят `SESSION_COOKIE_SECURE=1` и `TRUSTED_HOSTS=ваш.домен` (ссылки сброса
пароля строятся по адресу запроса, поэтому подменённый заголовок Host должен отклоняться). В режиме `APP_ENV=production` без
`SECRET_KEY` приложение не запускается.

Резервная копия базы: `./scripts/backup.sh` (файл `backups/microblog_ДАТА.sql.gz`), восстановление:
`./scripts/restore.sh файл`. Подробности — в [docs/db-admin.md](docs/db-admin.md).

## Тесты и качество кода

```bash
uv run pytest -q                     # 127 тестов, SQLite в памяти
uv run pytest --cov=app              # покрытие
uv run ruff check . && uv run ruff format --check .
uv run python scripts/export_schema.py --check    # docs/schema.sql соответствует моделям
```

## REST API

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

Списки постраничные: `?page=` и `?per_page=` (не более 100), в ответе блоки `_meta` и `_links`.
Ошибки приходят в JSON: `{"error": "Not Found", "message": "..."}`.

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

Архитектура и интеграции модулей описаны в [docs/architecture.md](docs/architecture.md).
