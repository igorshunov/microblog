# ER-модель базы данных Microblog

СУБД: PostgreSQL 16 (в разработке и тестах — SQLite, схема та же). Полный DDL — в
[`schema.sql`](schema.sql) (генерируется из моделей командой `uv run python scripts/export_schema.py`),
структура создаётся миграциями Alembic из каталога `migrations/versions/` (0001-0006).

## Диаграмма

```mermaid
erDiagram
    users ||--o{ posts : "пишет (posts.user_id)"
    users ||--o{ followers : "подписывается (follower_id)"
    users ||--o{ followers : "на него подписаны (followed_id)"
    users ||--o{ messages : "отправляет (sender_id)"
    users ||--o{ messages : "получает (recipient_id)"
    users ||--o{ notifications : "получает уведомления (user_id)"

    users {
        int id PK
        varchar(64) username UK "NOT NULL, CHECK length > 0"
        varchar(120) email UK "NOT NULL"
        varchar(256) password_hash "NOT NULL, хеш scrypt"
        varchar(140) about_me
        timestamptz last_seen
        timestamptz last_message_read_time
        varchar(64) token_hash UK "SHA-256 API-токена"
        timestamptz token_expiration
    }

    posts {
        int id PK
        varchar(280) body "NOT NULL, CHECK length > 0"
        timestamptz timestamp "NOT NULL, индекс"
        int user_id FK "NOT NULL, индекс, ON DELETE CASCADE"
    }

    followers {
        int follower_id PK, FK "ON DELETE CASCADE"
        int followed_id PK, FK "индекс, ON DELETE CASCADE"
    }

    messages {
        int id PK
        int sender_id FK "NOT NULL, индекс, ON DELETE CASCADE"
        int recipient_id FK "NOT NULL, индекс, ON DELETE CASCADE"
        varchar(280) body "NOT NULL, CHECK length > 0"
        timestamptz timestamp "NOT NULL, индекс"
    }

    notifications {
        int id PK
        varchar(128) name "NOT NULL, индекс"
        int user_id FK "NOT NULL, индекс, ON DELETE CASCADE"
        timestamptz timestamp "NOT NULL, индекс"
        json payload
    }
```

## Таблицы и связи

| Таблица | Назначение | Связи |
|---|---|---|
| `users` | учётные записи, профиль, хеш пароля, хеш API-токена | 1 : N к `posts`, `messages` (дважды), `notifications`; N : M к самой себе через `followers` |
| `posts` | записи (до 280 символов) | N : 1 к `users` (автор) |
| `followers` | подписки: «кто на кого подписан» (самосвязь N : M) | два внешних ключа на `users` |
| `messages` | личные сообщения | два внешних ключа на `users`: отправитель и получатель |
| `notifications` | уведомления для интерфейса (счётчик непрочитанных) | N : 1 к `users` |

## Нормализация (3НФ)

* **1НФ.** Все атрибуты атомарны, у каждой таблицы есть первичный ключ. `notifications.payload` —
  непрозрачное значение, которое приложение только отдаёт клиенту; по его содержимому запросы не строятся.
* **2НФ.** Таблицы с составным ключом одна — `followers`; в ней нет неключевых атрибутов. У остальных
  таблиц простой суррогатный ключ `id`, частичных зависимостей быть не может.
* **3НФ.** Транзитивных зависимостей нет: имя автора не дублируется в `posts` и `messages` (хранится
  только `user_id`), данные подписки не копируются в `users`, а количество подписчиков и непрочитанных
  сообщений вычисляется запросом и не хранится.

## Ограничения целостности

| Вид | Где | Что гарантирует |
|---|---|---|
| `PRIMARY KEY` | все таблицы | уникальность строки; у `followers` ключ составной, дубль подписки невозможен |
| `FOREIGN KEY ... ON DELETE CASCADE` | `posts`, `followers`, `messages`, `notifications` | нет «осиротевших» строк; удаление пользователя убирает его данные |
| `UNIQUE` (уникальный индекс) | `users.username`, `users.email`, `users.token_hash` | нет двух пользователей с одним именем, адресом или токеном |
| `NOT NULL` | обязательные поля всех таблиц | пустых обязательных значений не бывает |
| `CHECK` | `length(username) > 0`, `length(body) > 0`, `follower_id <> followed_id` | нет пустых текстов и подписки на самого себя |

## Индексы

* Внешние ключи: `ix_posts_user_id`, `ix_messages_sender_id`, `ix_messages_recipient_id`,
  `ix_notifications_user_id`, `ix_followers_followed_id` (по `follower_id` работает индекс первичного ключа).
* Время: `ix_posts_timestamp`, `ix_messages_timestamp`, `ix_notifications_timestamp` — выборки «новые
  сверху» и «после времени последнего прочтения».
* Уникальные: `ix_users_username`, `ix_users_email`, `ix_users_token_hash`.
* Полнотекстовый: `ix_posts_body_fts` — GIN по `to_tsvector('russian', body)`, только в PostgreSQL
  (проверено `EXPLAIN`: запрос поиска использует `Bitmap Index Scan on ix_posts_body_fts`).
