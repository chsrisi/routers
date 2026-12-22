-- Runs once, when the database volume is created (after the image's 10_postgis.sh, which
-- creates the postgis extension in POSTGRES_DB). Creates the app role routers_app with the
-- password from the app_password secret and hands it the routers database's public schema.
-- The backend connects as routers_app (DATABASE_URL); postgres stays the superuser.
\set app_password `cat /run/secrets/app_password`

\c routers
-- After \c: a session setting does not survive the reconnect (the psql variable does).
SET custom.app_password TO :'app_password';

CREATE EXTENSION IF NOT EXISTS postgis;

DO $$
DECLARE
    app_pw text := current_setting('custom.app_password', true);
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'routers_app') THEN
        IF app_pw IS NOT NULL AND app_pw <> '' THEN
            EXECUTE format('CREATE ROLE routers_app WITH LOGIN PASSWORD %L', app_pw);
        ELSE
            RAISE EXCEPTION 'app_password secret is empty';
        END IF;
    END IF;
    EXECUTE 'GRANT CONNECT, CREATE ON DATABASE routers TO routers_app';
    EXECUTE 'ALTER SCHEMA public OWNER TO routers_app';
END
$$;
