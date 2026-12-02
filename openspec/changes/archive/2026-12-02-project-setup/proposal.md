# Proposal

## Why

chess-tutor has no code yet: the repo only holds OpenSpec, Claude tooling and exploration notes. Every feature of the planned MVP (sync, analysis, insights, training; see `explore/chess-tutor/`) needs the same foundation first: a Python package, configuration, a SQLite database with a versioned schema, a local web server and a test harness. Building that once, in its own change, keeps the MVP changes focused on behavior.

## What Changes

- Add a `uv`-managed `pyproject.toml` (Python >= 3.12) with runtime deps `python-chess`, `fastapi`, `uvicorn`, `httpx` and dev deps `pytest`, `ruff`.
- Add the `src/chess_tutor/` package with empty sub-packages `sync`, `analysis`, `classify`, `insights`, `training`, `api`, and a `web/` placeholder page.
- Add configuration (Chess.com username, Stockfish path, database path) read from environment variables or a git-ignored `config.toml`, with a committed `config.example.toml`.
- Add SQLite bootstrap: a connection helper and migrations as plain numbered SQL files (`0001_init.sql`, ...) applied in order and tracked with `PRAGMA user_version`. The initial schema creates the tables `games`, `moves`, `tags`, `puzzles`, `notes`, `jobs`, `cache`.
- Add a FastAPI app bound to `127.0.0.1` with `GET /health`, and a `chess-tutor` CLI entry point (`serve`, `init-db`).
- Add `tests/` with smoke tests and a `tests/fixtures/pgn/` folder, a README (install Stockfish, set username, run), `.gitignore` entries for `*.sqlite`, `*.pgn` and `config.toml`, and point `.claude/hooks/run-tests.sh` at pytest.

### Out of scope

- Game sync from Chess.com, Stockfish analysis, move classification, insights and training logic, and any UI beyond the placeholder page (all belong to `chess-tutor-mvp`).
- Bundling a Stockfish binary (GPLv3); the user installs it and chess-tutor talks to it over UCI later.
- Job queues beyond the `jobs` table (no Redis/Celery), migration rollback, and a database migration library.
- Packaging/publishing to PyPI and CI configuration.

## Capabilities

### New Capabilities
- `app-config`: how chess-tutor resolves its settings (username, Stockfish path, database path) from environment variables, `config.toml` and defaults.
- `local-database`: the SQLite database file, its connection settings, and the versioned schema migrations applied at startup.
- `local-server`: the local HTTP server (bind address, health endpoint, placeholder web page) and the `chess-tutor` CLI that starts it and initializes the database.

### Modified Capabilities
- None (no existing specs).

## Impact

- New files: `pyproject.toml`, `uv.lock`, `src/chess_tutor/**`, `web/index.html`, `tests/**`, `config.example.toml`, `README.md`.
- Edited: `.gitignore`, `.claude/hooks/run-tests.sh` (default `TEST_CMD` becomes `uv run pytest`).
- Developer prerequisites: `uv` and a Stockfish binary installed on the machine (Stockfish is only checked, not run, in this change).
