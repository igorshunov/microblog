-- Microblog database schema (PostgreSQL 16).
-- Generated from the SQLAlchemy models by scripts/export_schema.py - do not edit by hand.
-- The same structure is created by the Alembic migrations in migrations/versions/.

CREATE TABLE users (
    id SERIAL NOT NULL,
    username VARCHAR(64) NOT NULL,
    email VARCHAR(120) NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    about_me VARCHAR(140),
    last_seen TIMESTAMP WITH TIME ZONE,
    last_message_read_time TIMESTAMP WITH TIME ZONE,
    token_hash VARCHAR(64),
    token_expiration TIMESTAMP WITH TIME ZONE,
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT ck_users_username_not_empty CHECK (length(username) > 0)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE UNIQUE INDEX ix_users_token_hash ON users (token_hash);

CREATE UNIQUE INDEX ix_users_username ON users (username);

CREATE TABLE followers (
    follower_id INTEGER NOT NULL,
    followed_id INTEGER NOT NULL,
    CONSTRAINT pk_followers PRIMARY KEY (follower_id, followed_id),
    CONSTRAINT ck_followers_not_self_follow CHECK (follower_id <> followed_id),
    CONSTRAINT fk_followers_follower_id_users FOREIGN KEY(follower_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_followers_followed_id_users FOREIGN KEY(followed_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_followers_followed_id ON followers (followed_id);

CREATE TABLE messages (
    id SERIAL NOT NULL,
    sender_id INTEGER NOT NULL,
    recipient_id INTEGER NOT NULL,
    body VARCHAR(280) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT pk_messages PRIMARY KEY (id),
    CONSTRAINT ck_messages_body_not_empty CHECK (length(body) > 0),
    CONSTRAINT fk_messages_sender_id_users FOREIGN KEY(sender_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_messages_recipient_id_users FOREIGN KEY(recipient_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_messages_recipient_id ON messages (recipient_id);

CREATE INDEX ix_messages_sender_id ON messages (sender_id);

CREATE INDEX ix_messages_timestamp ON messages (timestamp);

CREATE TABLE notifications (
    id SERIAL NOT NULL,
    name VARCHAR(128) NOT NULL,
    user_id INTEGER NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    payload JSON,
    CONSTRAINT pk_notifications PRIMARY KEY (id),
    CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_name ON notifications (name);

CREATE INDEX ix_notifications_timestamp ON notifications (timestamp);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE posts (
    id SERIAL NOT NULL,
    body VARCHAR(280) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    user_id INTEGER NOT NULL,
    CONSTRAINT pk_posts PRIMARY KEY (id),
    CONSTRAINT ck_posts_body_not_empty CHECK (length(body) > 0),
    CONSTRAINT fk_posts_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_posts_timestamp ON posts (timestamp);

CREATE INDEX ix_posts_user_id ON posts (user_id);

-- Full-text search index used by app/search.py on PostgreSQL.

CREATE INDEX IF NOT EXISTS ix_posts_body_fts ON posts USING gin (to_tsvector('russian', body));
