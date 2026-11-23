#!/bin/sh
# Creates the role and the extra database the auth server needs on a fresh
# PostgreSQL volume. The image already creates POSTGRES_USER and
# POSTGRES_DB, so only the auth side is added here.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  DO $$
  BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'linkpulse_auth') THEN
      CREATE ROLE linkpulse_auth LOGIN PASSWORD 'linkpulse_auth_pass';
    END IF;
  END
  $$;

  SELECT 'CREATE DATABASE linkpulse_auth OWNER linkpulse_auth'
  WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'linkpulse_auth')\gexec
EOSQL
