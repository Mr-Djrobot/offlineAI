#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -U postgres -v app_password="$APP_PASSWORD" <<'SQL'
CREATE ROLE aegis LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE aegis OWNER aegis;
\connect aegis
CREATE EXTENSION vector;
SQL
