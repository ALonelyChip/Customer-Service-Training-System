-- DATA MIGRATION: SQLite → MySQL
-- Run AFTER schema import, replace SQLite data

-- Migrate USERS from SQLite (manual or script)
INSERT INTO users (id, name
