-- Runs once, when the Postgres volume is first created.
-- A separate database for pytest, so tests never touch your dev data.
CREATE DATABASE tripweaver_test;
