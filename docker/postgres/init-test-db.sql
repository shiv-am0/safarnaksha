-- Runs once, when the Postgres volume is first created.
-- A separate database for pytest, so tests never touch your dev data.
CREATE DATABASE safarnaksha_test;
-- Separate database for Playwright end-to-end runs (frontend/e2e).
CREATE DATABASE safarnaksha_e2e;
