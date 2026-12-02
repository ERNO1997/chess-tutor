# Tasks

## 1. Schema migration 0002

- [x] 1.1 Add `src/chess_tutor/migrations/0002_import.sql`: the nullable columns on `games`, `moves` and `jobs.progress`, the `archives` table and the `games(played_at)` index, as in design.md (Schema). Done when `migrate` on a new database returns 2. (spec local-database: Game and move detail schema, Archive tracking table, Job progress)
- [x] 1.2 Update the tests that pin schema version 1 to the latest version: `tests/test_db.py` (fresh migrate, re-run no-op), `tests/test_api.py` (`/health` `schema_version`), `tests/test_cli.py` (`init-db` output). Done when `uv run pytest tests/test_db.py tests/test_api.py tests/test_cli.py` passes. (spec local-database: Ordered schema migrations)
- [x] 1.3 Add to `tests/test_db.py`: upgrading a version-1 database (injected migrations dir with only `0001`, then the real dir) keeps a game and its moves with NULL new columns; a fresh database has every new column, `archives` and `jobs.progress`. Done when `uv run pytest tests/test_db.py` passes. (spec local-database: Game and move detail schema, Archive tracking table, Job progress)

## 2. Contact setting

- [x] 2.1 Add `contact` to `Settings` and `ENV_VARS` (`CHESS_TUTOR_CONTACT`, default `""`) in `src/chess_tutor/config.py`, and add the `CHESS_TUTOR_CONTACT` cleanup to the `cwd` fixture in `tests/test_cli.py`. Done when `load_settings` returns `contact`. (spec app-config: Settings sources and precedence)
- [x] 2.2 Document `contact` in `config.example.toml` (optional; goes in the Chess.com `User-Agent`; env `CHESS_TUTOR_CONTACT`). Done when `load_settings` reads a copy of the file without error. (spec app-config: Committed example configuration)
- [x] 2.3 Extend `tests/test_config.py`: env overrides file for `contact`, empty by default. Done when `uv run pytest tests/test_config.py` passes. (spec app-config: Settings sources and precedence)

## 3. Chess.com client

- [x] 3.1 Create `src/chess_tutor/sync/client.py`: `ChessComClient(username, contact, transport=None, sleep=time.sleep)` with one `httpx.Client` (User-Agent from package version and contact, 10 s connect / 30 s read timeouts), `archives()` returning URLs newest first, `month(url)` returning the `games` list, and `UnknownUserError` on 404 for the archive list. Done when it imports and a manual `MockTransport` call returns reversed URLs. (spec game-import: Archive selection, Polite HTTP access, Unknown user; design: HTTP etiquette)
- [x] 3.2 Add retries to the client: on 429, 5xx and `httpx.TransportError`, up to 3 retries after 2/4/8 s (numeric `Retry-After` honoured, capped at 60 s), other 4xx fail at once; raise a `FetchError` after the last attempt. Done when a 429-then-200 call returns data. (spec game-import: Transient errors are retried)
- [x] 3.3 Add `tests/test_sync_client.py` with `httpx.MockTransport` and a recording `sleep`: User-Agent with and without contact, newest-first order, 404 → `UnknownUserError`, 429-then-200 succeeds with one wait, 503 ×4 raises after waits 2/4/8, `Retry-After: 5` waits 5, 400 is not retried. Done when it passes with no network. (spec game-import: Polite HTTP access, Transient errors are retried, Unknown user)

## 4. PGN parser

- [x] 4.1 Add `tests/fixtures/chesscom/month.json`: a short monthly archive response (Chess.com shape) with a rapid `600+5` game with `[%clk]` where the user plays black under different letter case, a daily game without clocks, and a Chess960 game. Done when the file parses as JSON. (design: Field mapping)
- [x] 4.2 Create `src/chess_tutor/sync/parser.py` with `GameRow`/`MoveRow` dataclasses and `parse_game(game_json, username)` filling the game fields (id from `uuid`, `played_at` from `UTCDate`/`UTCTime` with `end_time` fallback, `opening_eco`, color and ratings by case-insensitive match, NULLs when no match) and returning `None` for `rules != "chess"`. Done when it parses the fixture's rapid game. (spec game-import: Standard chess only, Game fields)
- [x] 4.3 Add move parsing to `parse_game`: one `MoveRow` per ply with `san`, `fen_before`, `clock_ms` and `time_spent_ms` (base for each side's first move, increment added, clamped at 0, NULL without clocks). Done when the rapid game yields as many moves as plies. (spec game-import: Move fields)
- [x] 4.4 Add `tests/test_sync_parser.py`: Chess960 → `None`; black user with mixed-case name gets color/ratings; `played_at` and `opening_eco` set; first and second white moves of the `600+5` game give the time spent from the spec scenario; daily game has NULL clocks. Done when it passes. (spec game-import: Standard chess only, Game fields, Move fields)

## 5. Importer

- [x] 5.1 Create `src/chess_tutor/sync/importer.py`: `run_sync(conn, client, username, on_progress, now)` selecting months (parse `year_month` from the URL, skip when `fetched_at >= start of next month UTC`), computing `months_total`, and returning a `SyncResult(months_done, months_total, games_new, failed_months)`. Done when it imports and returns an empty result for an empty archive list. (spec game-import: Archive selection, Sync progress)
- [x] 5.2 Add the per-month work to `run_sync`: fetch, parse, `INSERT OR IGNORE` games and moves and upsert `archives` in one transaction, count new games by `rowcount`, call `on_progress` after each month, catch per-month fetch/parse errors into `failed_months` without recording them, and let `UnknownUserError` propagate. Done when a run with a fake client stores the fixture's standard games. (spec game-import: Failed months are not recorded, Re-imports keep existing data, Sync progress)
- [x] 5.3 Add `tests/test_sync_importer.py` for selection with a fake client and pinned `now`: past month fetched after its end is skipped, current month and a month fetched before its end are refetched, newest-first order, `months_total` excludes skipped months. Done when it passes. (spec game-import: Archive selection)
- [x] 5.4 Extend `tests/test_sync_importer.py` for storage: refetch keeps a move's `eval_before_cp` and does not duplicate games, variants not stored, a failing middle month is not recorded while the others are, progress values after each month. Done when `uv run pytest tests/test_sync_importer.py` passes. (spec game-import: Re-imports keep existing data, Standard chess only, Failed months are not recorded, Sync progress)

## 6. CLI sync command

- [x] 6.1 Add the `sync` subcommand to `src/chess_tutor/cli.py`: error naming `username` and exit 1 when empty; otherwise connect, migrate, run `run_sync` with a real `ChessComClient`, print `YYYY-MM: N new games` per month and a summary, print failed months or `unknown Chess.com user: <name>` to stderr and exit 1 on failure. Done when `uv run chess-tutor --help` lists `sync`. (spec game-import: Foreground sync command, Unknown user; spec local-server: Command line entry point)
- [x] 6.2 Extend `tests/test_cli.py` (client factory monkeypatched to a fake): success prints month lines and summary and exits 0, missing username exits non-zero naming the setting, unknown user exits non-zero with the message, `--help` lists `sync`. Done when `uv run pytest tests/test_cli.py` passes. (spec game-import: Foreground sync command; spec local-server: Command line entry point)
- [x] 6.3 Update `README.md`: `contact` setting and `CHESS_TUTOR_CONTACT`, `uv run chess-tutor sync`, `POST /sync` and `GET /jobs/{id}` with a `curl` example. Done when each documented command exists. (proposal: What Changes)

## 7. Server sync endpoints

- [x] 7.1 In `src/chess_tutor/api/app.py` lifespan, after migrating, mark jobs with status `queued`/`running` as `failed` with error `interrupted`; store a client factory on `app.state` (default builds `ChessComClient` from settings). Done when the app starts with a stale running job and it reads `failed`. (spec local-server: Interrupted jobs are failed on startup)
- [x] 7.2 Add `POST /sync`: 400 naming `username` when empty; in a `BEGIN IMMEDIATE` transaction return an existing queued/running `sync` job id or insert a `queued` one; start a daemon thread with its own connection that sets `running`, writes `progress` JSON on each callback, and ends `done` or `failed` with `error`. Returns 202 `{"job_id": id}`. Done when a call against a fake client factory returns 202. (spec local-server: Start a sync over HTTP)
- [x] 7.3 Add `GET /jobs/{id}` returning `id, kind, status, error, progress` (decoded JSON) or 404. Register both routes before the static mount. Done when it answers for the job created in 7.2. (spec local-server: Job status endpoint)

## 8. Server sync tests

- [x] 8.1 Add `tests/test_api_sync.py` with `TestClient` and a fake client factory: `POST /sync` returns 202 and the job reaches `done` with final progress via `GET /jobs/{id}` (poll with a short timeout); a second `POST` while the first is running (fake client blocked on an event) returns the same id; empty username returns 400 and creates no job. Done when it passes. (spec local-server: Start a sync over HTTP, Job status endpoint)
- [x] 8.2 Extend `tests/test_api_sync.py`: unknown job id returns 404; a job left `running` in the database before startup reads `failed`/`interrupted` and a new `POST /sync` creates a new job; an unknown-user fake makes the job end `failed` with the message. Done when `uv run pytest tests/test_api_sync.py` passes. (spec local-server: Job status endpoint, Interrupted jobs are failed on startup; spec game-import: Unknown user)

## 9. QA and verification

- [ ] 9.1 Run `uv run pytest` and `uv run ruff check . && uv run ruff format --check .` on a clean `uv sync`; all pass with no network.
- [ ] 9.2 Upgrade check: copy a database created by the previous version (schema 1, with a game row), run `uv run chess-tutor init-db`, confirm version 2 and the game kept.
- [ ] 9.3 Live smoke test with a real username and `contact` set: `uv run chess-tutor sync` imports months newest first and prints a summary; a second run requests only the archive list and the current month (and the previous month if it was fetched before its end); spot-check a game's color, ratings, `played_at` and a few moves' `clock_ms`/`time_spent_ms` against chess.com.
- [ ] 9.4 With `uv run chess-tutor serve`: `curl -X POST 127.0.0.1:8000/sync` returns 202, a second call returns the same id, `GET /jobs/{id}` shows progress rising to `done`; with an empty username `POST /sync` returns 400.
- [ ] 9.5 Run `openspec validate import-games --strict` and confirm every spec scenario maps to a passing test or a check above.
