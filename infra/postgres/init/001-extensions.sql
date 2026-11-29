-- Runs once, when the PostgreSQL data volume is created.
-- Migrations must repeat these statements: restored and test databases skip this file.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;
