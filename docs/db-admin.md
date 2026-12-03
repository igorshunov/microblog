# Администрирование базы данных

Практическая часть ПМ.11: пользователи и права, настройка, резервное копирование, контроль целостности.
Все команды проверены на PostgreSQL (клиентские — на 18, образ в `docker-compose.yml` — 16-alpine).

## 1. Пользователи и права

Скрипт [`roles.sql`](roles.sql) создаёт три роли по принципу наименьших привилегий:

| Роль | Для чего | Права |
|---|---|---|
| `microblog_owner` | владелец объектов, запускает миграции (`flask db upgrade`) | все права на схему `public` |
| `microblog_app` | подключение веб-приложения | `SELECT/INSERT/UPDATE/DELETE` на таблицах, `USAGE` на последовательностях; **без** DDL и без доступа к `alembic_version`; не более 20 соединений |
| `microblog_readonly` | отчёты и поддержка | `SELECT` по столбцам `users(id, username, about_me, last_seen)` и таблицам `posts`, `followers`; хеши паролей, токены, адреса почты и личные сообщения недоступны |

```bash
psql -U postgres -d microblog -v owner_password=... -v app_password=... -v readonly_password=... -f docs/roles.sql
```

Проверка (результат реального прогона): `microblog_app` вставляет строки, но `DROP TABLE posts` даёт
`must be owner of table posts`; `microblog_readonly` на `SELECT password_hash FROM users` получает
`permission denied`. В `docker-compose.yml` роли задаются переменными: приложение подключается как
`APP_DB_USER` (`DATABASE_URL`), миграции при старте контейнера (`boot.sh`) выполняются как `MIGRATE_DB_USER`
(`MIGRATE_DATABASE_URL`). Если переменные пусты (локальный запуск), обе роли — суперпользователь базы.
На боевом сервере приложение работает под `microblog_app`, миграции — под `microblog_owner`
(скрипт применения ролей к работающей базе — `deploy/apply_db_roles.sh` в папке практики). Доступ к PostgreSQL снаружи закрыт: порт БД в compose не публикуется, к ней ходит
только контейнер `web` по внутренней сети.

## 2. Конфигурация

* Параметры подключения приложения — только переменные окружения (`DATABASE_URL`, `POSTGRES_*` в `.env`,
  файл не попадает в git). Схема `postgres://` автоматически приводится к драйверу `psycopg 3`.
* Данные PostgreSQL лежат в именованном томе `pgdata`, переживают пересоздание контейнера.
* Проверка живости БД: `pg_isready` в `healthcheck` сервиса `db`; `web` стартует только после неё
  (`depends_on: condition: service_healthy`) и опрашивается `GET /healthz`.
* Типовые настройки для небольшой нагрузки (задаются через `command:` или `postgresql.conf`):
  `max_connections = 50` (у gunicorn 2 воркера, роль приложения ограничена 20 соединениями),
  `shared_buffers = 25%` ОЗУ, `log_min_duration_statement = 500` (журнал медленных запросов).
* Часовой пояс хранения — UTC (`timestamptz`), отображение переводится в `TIMEZONE`.

## 3. Резервное копирование и восстановление

```bash
./scripts/backup.sh                      # backups/microblog_YYYY-MM-DD_HHMMSS.sql.gz
KEEP_DAYS=30 ./scripts/backup.sh         # хранить 30 дней (по умолчанию 14)
./scripts/restore.sh backups/microblog_2026-12-03_031500.sql.gz              # в рабочую базу
./scripts/restore.sh backups/microblog_2026-12-03_031500.sql.gz restore_test # в новую базу, для проверки
```

`backup.sh` выполняет `pg_dump --clean --if-exists --no-owner` внутри контейнера `db`, сжимает вывод,
проверяет архив (`gzip -t`), выставляет права `600` и удаляет копии старше `KEEP_DAYS`. Расписание — cron:
`15 3 * * * cd /srv/microblog && ./scripts/backup.sh`. Копия — логическая (SQL), её можно развернуть в
любой версии PostgreSQL. Копию нужно периодически проверять восстановлением в новую базу (второй аргумент `restore.sh`) и сверкой
числа строк с рабочей. После восстановления в рабочую базу `restore.sh` возвращает таблицы роли
`microblog_owner`, если она есть (копия снимается без владельцев).

## 4. Целостность и контроль

* Ограничения на уровне СУБД (ключи, `NOT NULL`, `UNIQUE`, `CHECK`, `ON DELETE CASCADE`) описаны в
  [`er.md`](er.md); приложение не может их обойти. В SQLite для тестов включается `PRAGMA foreign_keys=ON`.
* Эти ограничения проверяются автотестами (`tests/test_models.py`): дубль имени и почты, пост без автора,
  подписка на себя, каскадное удаление.
* Все изменения схемы идут через миграции Alembic (`migrations/`), у них есть `downgrade`; актуальность
  `docs/schema.sql` проверяет тест `tests/test_schema_export.py`.
* Запросы только через ORM с параметрами; единственный «сырой» фрагмент SQL — имя конфигурации поиска,
  оно проверяется регулярным выражением (`app/search.py`).
* Полезные проверки: `SELECT count(*) FROM posts p LEFT JOIN users u ON u.id = p.user_id WHERE u.id IS NULL;`
  (должно быть 0), `\d+ posts` — индексы и ограничения, `EXPLAIN` запроса поиска — использование GIN-индекса.
