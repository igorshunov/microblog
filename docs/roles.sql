-- Database users and privileges for Microblog (PostgreSQL 16).
--
-- Principle of least privilege:
--   microblog_owner     owns the schema objects, used only to run migrations (flask db upgrade)
--   microblog_app       what the web application connects as: data changes only, no DDL
--   microblog_readonly  reporting / support: reads non-sensitive columns only
--
-- Run once as a superuser, connected to the application database:
--   psql -U postgres -d microblog -v owner_password=... -v app_password=... \
--        -v readonly_password=... -f docs/roles.sql
-- Then run the migrations as microblog_owner (MIGRATE_DATABASE_URL, see boot.sh) and point the
-- application's DATABASE_URL at microblog_app (docker-compose.yml: APP_DB_* and MIGRATE_DB_*).

CREATE ROLE microblog_owner LOGIN PASSWORD :'owner_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE microblog_app LOGIN PASSWORD :'app_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 20;
CREATE ROLE microblog_readonly LOGIN PASSWORD :'readonly_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 5;

-- Nobody but the owner may create objects in the schema, and PUBLIC gets nothing.
REVOKE ALL ON DATABASE microblog FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE microblog TO microblog_owner, microblog_app, microblog_readonly;
GRANT ALL ON SCHEMA public TO microblog_owner;
GRANT USAGE ON SCHEMA public TO microblog_app, microblog_readonly;

-- Tables created later by migrations (run as microblog_owner) get the same grants.
ALTER DEFAULT PRIVILEGES FOR ROLE microblog_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO microblog_app;
ALTER DEFAULT PRIVILEGES FOR ROLE microblog_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO microblog_app;

-- Tables that already exist (if the schema was created before the roles, e.g. by the superuser of
-- the postgres Docker image): hand them to the owner role. Indexes and the sequences of identity
-- columns follow their table.
DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO microblog_owner', t.tablename);
    END LOOP;
END $$;

GRANT ALL ON ALL TABLES IN SCHEMA public TO microblog_owner;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO microblog_owner;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO microblog_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO microblog_app;
REVOKE ALL ON alembic_version FROM microblog_app;   -- the application never touches migrations

-- Read-only role: column-level grants keep password hashes, tokens, e-mail addresses and
-- private messages out of reach.
GRANT SELECT (id, username, about_me, last_seen) ON users TO microblog_readonly;
GRANT SELECT ON posts, followers TO microblog_readonly;
