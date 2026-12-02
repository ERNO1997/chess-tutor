# Design

## Context

See proposal.md for the motivation and `explore/import-games/notes.md` for the explored decisions and discarded alternatives; the data model comes from the artifact linked there.

Current state: `0001_init.sql` creates thin `games`/`moves` tables and a `jobs` table (`id, kind, payload, status, error, created_at, updated_at`) with no progress column. `db.migrate` applies numbered SQL files in transactions. `config.Settings` has `username`, `stockfish_path`, `db_path`. The server (`api/app.py`) opens a short-lived connection per request; `cli.py` has `serve` and `init-db`. `src/chess_tutor/sync/` is an empty package. `httpx` and `python-chess` are already dependencies. Tests use `tmp_path` databases and must run without network.

## Goals / Non-Goals

**Goals:**
- One sync engine used by both the CLI and the server, testable without the network.
- Re-runnable: a sync can be interrupted or repeated at any time without losing or duplicating data.

**Non-Goals:**
- Parallel downloads, conditional requests (ETag/Last-Modified), or partial-month resume.
- A generic job runner: only the `sync` job kind is handled here.

## Decisions

### Module layout in `src/chess_tutor/sync/`
- `client.py` — `ChessComClient(username, contact, transport=None)`: `archives()` returns archive URLs newest first; `month(url)` returns the month's `games` list. Owns User-Agent, timeouts, retries and the 404 → `UnknownUserError` mapping. An injectable `httpx` transport lets tests use `httpx.MockTransport`; an injectable `sleep` keeps retry tests instant.
- `parser.py` — pure functions: `parse_game(game_json, username) -> (GameRow, list[MoveRow]) | None` (None for variants). No database access.
- `importer.py` — `run_sync(conn, client, username, on_progress, now=...) -> SyncResult`: archive selection, per-month fetch → parse → insert in one transaction, `archives` upsert, progress callback. Both entry points call it.

Alternative considered: one module doing everything. Rejected because the parser is the part most worth unit-testing in isolation, and the client's retry logic should not be tested through the database.

### Schema (migration `0002_import.sql`)
`ALTER TABLE ... ADD COLUMN` for each new nullable column (`games`: `color TEXT`, `my_rating INTEGER`, `opp_rating INTEGER`, `opening_eco TEXT`, `played_at TEXT` as ISO-8601 UTC; `moves`: `eval_before_cp INTEGER`, `eval_after_cp INTEGER`, `best_move TEXT`, `class TEXT`, `phase TEXT`, `gap_to_2nd_cp INTEGER`, `time_spent_ms INTEGER`; `jobs`: `progress TEXT`), plus `CREATE TABLE archives (url TEXT PRIMARY KEY, year_month TEXT NOT NULL, fetched_at TEXT NOT NULL, game_count INTEGER NOT NULL)` and an index on `games(played_at)`. SQLite `ADD COLUMN` keeps rows, so no table rebuild. `jobs.progress` is a new column rather than reusing `payload`, which holds a job's input.

### Archive selection
`year_month` is parsed from the archive URL (`.../games/YYYY/MM`). A month is skipped when `archives.fetched_at >= first instant of the following month (UTC)`. `now` is injected so tests can pin the date. `months_total` counts the months not skipped.

### Field mapping
From the Chess.com game JSON: `uuid` → `games.id` (stable primary key), `url`, `time_class`, `time_control`, `white.username`/`black.username`, `pgn`, `end_time`, `rules` (only `chess` is imported), ratings from `white.rating`/`black.rating`. From the PGN headers: `Result` → `result`, `ECO` → `opening_eco`, `UTCDate` + `UTCTime` → `played_at` (fallback: `end_time` when the headers are missing). `color` is the side whose username matches the setting case-insensitively; if neither matches, the game is still stored with `color`, `my_rating` and `opp_rating` NULL.

### Moves and time spent
Walk the mainline with python-chess: `fen_before = board.fen()` before each push, `san = board.san(move)`, `clock_ms` from `node.clock()` (seconds → ms, rounded). Time control `B+I` gives base `B` s and increment `I` s; `time_spent_ms = prev_clock_ms(mover) - clock_ms + I*1000`, with `prev_clock_ms = B*1000` for each side's first move, clamped at 0. Daily games (`1/86400`) and games without `[%clk]` get NULL clock and time spent.

### Idempotent inserts
`INSERT OR IGNORE` on `games` (PK `id`) and `moves` (PK `game_id, ply`), so refetching a month never touches stored rows or their analysis columns. `games_new` counts rows actually inserted (`cursor.rowcount`). Each month is one transaction: its games, moves and the `archives` upsert (`INSERT ... ON CONFLICT(url) DO UPDATE`) commit together, so a failed month leaves no record and an interrupted sync resumes cleanly.

### HTTP etiquette
One `httpx.Client` per sync, sequential calls only. `User-Agent: chess-tutor/<package version>` plus ` (+<contact>)` when set; version from `importlib.metadata.version("chess-tutor")`. Timeouts: 10 s connect, 30 s read. Retries on 429, 5xx, `httpx.TransportError` (timeouts included): up to 3 retries after waits of 2, 4 and 8 s; on 429 a numeric `Retry-After` is honoured, capped at 60 s. A 404 on the archive list raises `UnknownUserError`; any other 4xx fails that request without retry. This settles the open question on backoff timings and timeouts.

### Settings
`contact` joins `Settings` and `ENV_VARS` (`CHESS_TUTOR_CONTACT`), default `""`. `config.example.toml` documents it as optional and explains it goes in the `User-Agent` so Chess.com can reach whoever runs the tool.

### CLI
`chess-tutor sync`: loads settings, connects and migrates, then `run_sync` with an `on_progress` that prints `YYYY-MM: N new games` per month and a final `synced M months, N new games` (or `failed months: ...` to stderr and exit 1). It does not create a `jobs` row: the CLI is foreground and the jobs table tracks server work.

### Server
`POST /sync`: in one `BEGIN IMMEDIATE` transaction, return the id of a `sync` job with status `queued`/`running` if any; otherwise insert a `queued` job and start a `threading.Thread(daemon=True)` running the sync. The thread opens its own connection, sets `running`, writes `progress` JSON on each callback, then `done` or `failed` with `error`. FastAPI's `BackgroundTasks` was rejected because the work must outlive the request and needs its own connection; a thread is enough for one user. The lifespan marks leftover `queued`/`running` jobs `failed` / `interrupted` after migrating. `GET /jobs/{id}` reads the row and decodes `progress`.

The client factory is stored on `app.state` so tests can inject a mock transport.

## Risks / Trade-offs

- [Chess.com changes its JSON or PGN format] → Parser tests use fixtures copied from real archive responses; missing optional fields map to NULL rather than failing the game.
- [A first sync of many years takes minutes] → Sequential by design (polite access); per-month commits make interruption safe and progress is visible.
- [SQLite writes from the sync thread while requests read] → WAL is already on; the thread uses its own connection and short per-month transactions.
- [Daemon thread dies with the server mid-month] → That month's transaction rolls back; startup marks the job `interrupted`; the next sync refetches it.
- [Username matching fails for renamed accounts] → Game still stored with NULL color/ratings; noted for a later change.

## Migration Plan

`migrate` applies `0002` automatically on `init-db`, `serve` and `sync`. Additive only (new nullable columns and a new table), so existing data is kept. Rollback: restore the previous database file; there is no down migration.
