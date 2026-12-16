#!/bin/sh
# Crea la base de datos de tests junto a la principal.
# PostgreSQL ejecuta este script solo al inicializar un volumen vacío.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v test_db="$POSTGRES_TEST_DB" <<'SQL'
CREATE DATABASE :"test_db";
SQL
