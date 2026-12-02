# Design

## Context

The repo has no application code (see proposal.md - Why). Stack and architecture were chosen during exploration: `explore/project-setup/notes.md` and `explore/chess-tutor/notes.md`, with the architecture write-up at https://claude.ai/artifact/NnMf5XGHnSUpx31ZEScx75. The folder is not a git repository yet; the `.gitignore` requirements take effect once it is.

## Goals / Non-Goals

**Goals:**
- One Python package and one SQLite file that every later MVP change builds on, with no structural rework.
- `uv sync && uv run chess-tutor serve` works on a fresh clone with only `uv` installed.
- Tests run with `uv run pytest` and need neither network nor Stockfish.

**Non-Goals:**
- Real column sets beyond what the MVP is sure to need; later changes add columns through new migrations.
- Async database access, an ORM, or connection pooling.

## Decisions

### Layout: `src/` package managed by uv
`src/chess_tutor/` with sub-packages `sync`, `analysis`, `classify`, `insights`, `training`, `api` (each only an `__init__.py` here), plus `config.py`, `db.py`, `cli.py`, `migrations/*.sql`. `web/index.html` sits at the repo root and is mounted as static files. `requires-python = ">=3.12"`; `[project.scripts] chess-tutor = "chess_tutor.cli:main"`; hatchling build backend so `uv sync` installs the package editable.
- Alternative: flat layout. Rejected: `src/` prevents tests from importing the working tree by accident.

### Config: stdlib `tomllib` + a frozen dataclass
`load_settings(env=os.environ, cwd=Path.cwd())` returns `Settings(username, stockfish_path, db_path)`, applying env > `config.toml` > defaults. Injected `env`/`cwd` keep tests hermetic.
- Alternative: pydantic-settings. Rejected: an extra dependency for three fields.

### Migrations: numbered SQL files + `PRAGMA user_version`
Files `src/chess_tutor/migrations/NNNN_<name>.sql`, loaded with `importlib.resources`. `migrate(conn)` reads `user_version`, runs each newer file inside `BEGIN … COMMIT` with `executescript`, then sets `user_version` to that file's number in the same transaction. A failure rolls back and raises an error naming the file. Chosen by the user over a migration library.
- Alternative: yoyo/alembic. Rejected: rollback support and history tables are unneeded for one local user.

### Connections: `connect(path)` helper
Opens `sqlite3.connect(path)`, creates the parent dir, sets `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, and `row_factory=sqlite3.Row`. Synchronous `sqlite3` is enough; FastAPI handlers needing the DB use a per-request connection dependency.

### Initial schema (`0001_init.sql`)
Minimal columns, keyed for the MVP:
- `games(id TEXT PK /* chess.com uuid */, url, time_class, time_control, white, black, result, end_time INTEGER, pgn TEXT, imported_at)`
- `moves(game_id REFERENCES games ON DELETE CASCADE, ply INTEGER, san, fen_before, clock_ms INTEGER, PRIMARY KEY(game_id, ply))`
- `tags(id INTEGER PK, game_id REFERENCES games, ply INTEGER NULL, tag TEXT)`
- `puzzles(id INTEGER PK, game_id REFERENCES games, ply, fen, solution TEXT, created_at)`
- `notes(id INTEGER PK, game_id REFERENCES games, ply NULL, body TEXT, created_at)`
- `jobs(id INTEGER PK, kind, payload TEXT /* JSON */, status TEXT CHECK(status IN ('queued','running','done','failed')), error, created_at, updated_at)`
- `cache(key TEXT PK, value TEXT, expires_at INTEGER NULL)`

### Server: FastAPI app factory + uvicorn
`create_app(settings)` builds the app; its lifespan runs `migrate` before serving. `/health` returns `{status, schema_version, stockfish_found}`. `/` serves `web/index.html` via `StaticFiles(html=True)` mounted last. `serve` calls `uvicorn.run(app, host="127.0.0.1", port=args.port)`; the host is not configurable.

### CLI: stdlib `argparse`
Subcommands `serve [--port]` and `init-db`. argparse already prints usage and exits 2 on unknown subcommands.
- Alternative: typer/click. Rejected: an extra dependency for two commands.

### Tests and tooling
`tests/conftest.py` gives a `tmp_settings` fixture (tmp dir db, empty env). Server tests use FastAPI `TestClient` (httpx). `tests/fixtures/pgn/` holds a small sample PGN and is excluded from the `*.pgn` ignore rule. `ruff` configured in `pyproject.toml` (line length 100, target py312). `.claude/hooks/run-tests.sh` default `TEST_CMD` becomes `uv run pytest -q`.

## Risks / Trade-offs

- [Schema columns guessed before the MVP specs exist] → Later changes add columns via new migrations; nothing has data yet, so `0001` may still be edited until the MVP ships.
- [WAL creates `-wal`/`-shm` side files] → Ignore pattern covers `*.sqlite*`.
- [`executescript` issues its own COMMIT before running] → Migration runner wraps file contents in explicit `BEGIN;…COMMIT;` itself rather than relying on the connection's transaction handling; a test forces a failing migration to prove rollback.
- [Binding to 127.0.0.1 only] → Intended for privacy; LAN access is out of scope.
