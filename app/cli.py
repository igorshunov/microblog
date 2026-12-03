"""Custom `flask` commands."""

import os
import secrets
from datetime import timedelta

import click
from sqlalchemy import select

from app.extensions import db
from app.models import Message, Post, User
from app.timeutil import utcnow

DEMO_ABOUT = "Демонстрационный аккаунт для проверки Microblog."

SAMPLE_USERS = {
    "alice": "Backend-разработчик. Пишу на Flask и люблю PostgreSQL.",
    "bob": "Студент колледжа, изучаю интеграцию программных модулей.",
    "carol": "Тестировщик: если что-то можно сломать, я это найду.",
    "dave": "Администратор баз данных. Резервные копии - это святое.",
}

# (author, text, hours ago)
SAMPLE_POSTS = [
    ("alice", "Первый пост в Microblog! Разбираю Flask Mega-Tutorial.", 70),
    ("bob", "Настроил миграции Alembic, схема базы теперь под контролем.", 64),
    ("carol", "Написала первые тесты на pytest, 20 штук и все зелёные.", 58),
    (
        "dave",
        "Резервная копия, которую не проверяли на восстановление, не считается копией.",
        52,
    ),
    ("demo", "Привет! Это демонстрационный аккаунт Microblog.", 48),
    (
        "alice",
        "В PostgreSQL есть полнотекстовый поиск: to_tsvector и plainto_tsquery.",
        44,
    ),
    ("bob", "Разобрался, как работает токенная аутентификация в REST API.", 40),
    ("carol", "Нашла баг в пагинации на последней странице. Уже в трекере.", 36),
    ("demo", "Подписался на коллег, лента стала куда интереснее.", 30),
    ("dave", "Индексы по внешним ключам ускорили выборку ленты в разы.", 26),
    ("alice", "Docker Compose поднимает приложение и базу одной командой.", 22),
    ("bob", "Первый деплой прошёл успешно, сайт открывается!", 18),
    ("carol", "Проверяю защиту: CSRF-токены на всех формах, пароли хранятся хешами.", 14),
    ("demo", "Пробую личные сообщения и счётчик непрочитанных.", 10),
    ("dave", "Ротация логов настроена, диск больше не переполнится.", 6),
    ("alice", "Кто ещё любит Flask за простоту? Поиск по записям работает по словам.", 2),
]

# follower -> followed
SAMPLE_FOLLOWS = [
    ("demo", "alice"),
    ("demo", "bob"),
    ("demo", "carol"),
    ("alice", "demo"),
    ("alice", "bob"),
    ("bob", "demo"),
    ("carol", "demo"),
    ("carol", "alice"),
    ("dave", "alice"),
]

# (sender, recipient, text, hours ago)
SAMPLE_MESSAGES = [
    ("alice", "demo", "Привет! Видела твой пост, отличная идея.", 5),
    ("bob", "demo", "Можешь посмотреть мои миграции? Нужен второй взгляд.", 3),
    ("demo", "alice", "Спасибо! Посмотрю вечером.", 2),
]


def get_or_create_user(username, about_me, email=None, password=None):
    """Return (user, created); a missing password becomes a random one."""
    user = db.session.scalar(select(User).where(User.username == username))
    if user is not None:
        return user, False
    user = User(username=username, email=email or f"{username}@example.com", about_me=about_me)
    user.set_password(password or secrets.token_urlsafe(16))
    db.session.add(user)
    return user, True


def add_sample_posts(users, created):
    now = utcnow()
    for author, text, hours in SAMPLE_POSTS:
        if author in created:
            timestamp = now - timedelta(hours=hours)
            db.session.add(Post(body=text, author=users[author], timestamp=timestamp))


def add_sample_messages(users):
    now = utcnow()
    for sender, recipient, text, hours in SAMPLE_MESSAGES:
        timestamp = now - timedelta(hours=hours)
        db.session.add(
            Message(
                author=users[sender], recipient=users[recipient], body=text, timestamp=timestamp
            )
        )
    db.session.flush()
    for user in users.values():
        user.add_notification("unread_message_count", user.unread_message_count())


def demo_credentials():
    """Return (username, password, generated) for the demo account."""
    name = os.environ.get("DEMO_USER") or "demo"
    password = os.environ.get("DEMO_PASSWORD")
    return name, password or secrets.token_urlsafe(9), not password


def create_users(demo_name, demo_password):
    """Return ({key: user}, {keys of users created by this run})."""
    specs = {"demo": (demo_name, DEMO_ABOUT, os.environ.get("DEMO_EMAIL"), demo_password)}
    specs.update({name: (name, about, None, None) for name, about in SAMPLE_USERS.items()})
    users, created = {}, set()
    for key, (username, about, email, password) in specs.items():
        users[key], was_created = get_or_create_user(username, about, email, password)
        if was_created:
            created.add(key)
    db.session.flush()
    return users, created


def restore_demo_password(user, password):
    """Put back the published demo password if someone managed to change it."""
    if not user.check_password(password):
        user.set_password(password)
        click.echo(f"Demo user {user.username!r}: password restored from DEMO_PASSWORD.")


def report(demo_name, demo_password, generated, created):
    if "demo" not in created:
        click.echo(f"Demo user {demo_name!r} already exists.")
    elif generated:
        click.echo(f"Demo user created: {demo_name} / {demo_password}")
    else:
        click.echo(f"Demo user created: {demo_name} (password taken from DEMO_PASSWORD)")
    click.echo(f"Seeded users: {', '.join(sorted(created)) or 'none (already present)'}")


@click.command("seed")
def seed_command():
    """Create a demo user and sample users, posts, follows and messages (idempotent)."""
    demo_name, demo_password, generated = demo_credentials()
    users, created = create_users(demo_name, demo_password)
    if "demo" not in created and not generated:
        restore_demo_password(users["demo"], demo_password)
    add_sample_posts(users, created)
    for follower, followed in SAMPLE_FOLLOWS:
        users[follower].follow(users[followed])
    if "demo" in created:
        add_sample_messages(users)
    db.session.commit()
    report(demo_name, demo_password, generated, created)
