# Tasks

## 1. Scaffold the Python project

Note: more than 4 files because task 1.2 creates eight one-line `__init__.py` files as one atomic package skeleton; the group is still one layer (scaffolding).

- [x] 1.1 Create `pyproject.toml` (hatchling backend, `requires-python = ">=3.12"`, deps `python-chess`, `fastapi`, `uvicorn`, `httpx`; dev group `pytest`, `ruff`; `[project.scripts] chess-tutor = "chess_tutor.cli:main"`; ruff line length 100, target py312) and run `uv sync` to produce `uv.lock`. Done when `uv sync` succeeds. (design: Layout)
- [x] 1.2 Create `src/chess_tutor/__init__.py` and empty sub-packages `sync`, `analysis`, `classify`, `insights`, `training`, `api` (each an `__init__.py`), plus a stub `src/chess_tutor/cli.py` with `main()` that exits 0. Done when `uv run python -c "import chess_tutor.sync, chess_tutor.api"` succeeds. (design: Layout)
- [x] 1.3 Add `web/index.html`: a static placeholder page with `<title>chess-tutor</title>`. Done when the file exists and is valid HTML. (spec local-server: Placeholder web page)
- [x] 1.4 Add to `.gitignore`: `*.sqlite*`, `*.pgn`, `!tests/fixtures/pgn/*.pgn`, `config.toml`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`. Done when the entries are present. (spec app-config: Committed example configuration; spec local-database: Database files are not committed)

## 2. Configuration

- [x] 2.1 Implement `src/chess_tutor/config.py`: frozen `Settings(username, stockfish_path, db_path)` and `load_settings(env, cwd)` applying env > `config.toml` > defaults (`db_path` defaults to `cwd/chess-tutor.sqlite`), raising a `ConfigError` naming `config.toml` on invalid TOML. Done when it imports and returns defaults with no file. (spec app-config: Settings sources and precedence, Invalid config file is reported)
- [x] 2.2 Add `config.example.toml` with `username`, `stockfish_path`, `db_path`, each commented. Done when `load_settings` reads a copy of it without error. (spec app-config: Committed example configuration)
- [x] 2.3 Add `tests/conftest.py` (fixture `tmp_settings`: tmp dir, empty env) and `tests/test_config.py` covering env-over-file, file-only, no-file defaults, malformed TOML. Done when `uv run pytest tests/test_config.py` passes. (spec app-config scenarios)

## 3. Database layer

- [x] 3.1 Add `src/chess_tutor/migrations/0001_init.sql` creating `games`, `moves`, `tags`, `puzzles`, `notes`, `jobs`, `cache` as in design.md (Initial schema), with foreign keys to `games`. Done when the SQL runs cleanly in `sqlite3 :memory:`. (spec local-database: Initial schema)
- [x] 3.2 Implement `src/chess_tutor/db.py`: `connect(path)` (creates parent dir; `foreign_keys=ON`, WAL, `sqlite3.Row`), `schema_version(conn)`, and `migrate(conn)` applying numbered files newer than `PRAGMA user_version` in order, each wrapped in explicit `BEGIN;…COMMIT;` with `user_version` set inside it, rolling back and raising an error naming the file on failure. Done when `migrate` on a new file reports version 1. (spec local-database: Database file at the configured path, Ordered schema migrations, Connection settings)

## 4. Database tests

- [x] 4.1 Add `tests/test_db.py` for `connect`: file and parent dir created, foreign keys enforced (insert into `moves` with unknown game id fails). Done when those tests pass. (spec local-database: Database file at the configured path, Connection settings)
- [x] 4.2 Extend `tests/test_db.py` for `migrate`: fresh db reaches latest version with all seven tables, re-run is a no-op, a failing migration (injected migrations dir) rolls back and keeps the previous version. Done when `uv run pytest tests/test_db.py` passes. (spec local-database: Ordered schema migrations, Initial schema)

## 5. Server and CLI

- [x] 5.1 Implement `src/chess_tutor/api/app.py`: `create_app(settings)` with a lifespan that connects and migrates, `GET /health` returning `{status, schema_version, stockfish_found}`, and `web/` mounted at `/` via `StaticFiles(html=True)` after the API routes. Done when `create_app` imports and `/health` answers in a quick `TestClient` call. (spec local-server: Health endpoint, Database ready on startup, Placeholder web page)
- [x] 5.2 Replace the stub `src/chess_tutor/cli.py` with argparse subcommands `serve [--port 8000]` (uvicorn on `127.0.0.1` only) and `init-db` (connect + migrate, print schema version); `ConfigError` exits non-zero with its message. Done when `uv run chess-tutor --help` lists both subcommands. (spec local-server: Local-only binding, Command line entry point)

## 6. Server and CLI tests

- [x] 6.1 Add `tests/test_api.py` with `TestClient`: `/health` 200 with `status ok` and `schema_version` 1, `stockfish_found` false for empty and missing paths and true for an existing file, `/` returns HTML with `chess-tutor` in the title, database created on startup. Done when it passes. (spec local-server: Health endpoint, Placeholder web page, Database ready on startup)
- [x] 6.2 Add `tests/test_cli.py`: `init-db` creates the db, prints the version and exits 0; an unknown subcommand exits non-zero with usage; `serve` passes host `127.0.0.1` and the given `--port` to uvicorn (uvicorn.run monkeypatched). Done when it passes. (spec local-server: Command line entry point, Local-only binding)

## 7. Docs, fixtures and tooling

- [x] 7.1 Add `tests/fixtures/pgn/sample.pgn` (one short public-domain game) and `tests/test_smoke.py` that parses it with python-chess and imports every sub-package. Done when it passes. (design: Tests and tooling)
- [x] 7.2 Write `README.md`: prerequisites (uv, Stockfish install per OS), copy `config.example.toml` to `config.toml` and set username/Stockfish path, `uv sync`, `uv run chess-tutor init-db`, `uv run chess-tutor serve`, `uv run pytest`. Done when each documented command exists. (proposal: What Changes)
- [x] 7.3 Change the default `TEST_CMD` in `.claude/hooks/run-tests.sh` from `npm test` to `uv run pytest -q`. Done when `RUN_QA=1` with a stop payload runs pytest. (design: Tests and tooling)

## 8. QA and verification

- [ ] 8.1 Run `uv run pytest` and `uv run ruff check . && uv run ruff format --check .` on a clean `uv sync`; all pass with no network and no Stockfish installed.
- [ ] 8.2 Follow the README from a fresh copy: `init-db` prints version 1; `serve` then `curl 127.0.0.1:8000/health` returns the expected JSON, `/` shows the placeholder, and the port is not reachable on the machine's LAN address.
- [ ] 8.3 Check ignore rules (after `git init` if the repo has none): `config.toml`, `chess-tutor.sqlite*` and a stray `x.pgn` are ignored, `tests/fixtures/pgn/sample.pgn` is not.
- [ ] 8.4 Run `openspec validate project-setup --strict` and confirm every spec scenario maps to a passing test or a check above.
