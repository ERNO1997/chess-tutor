# Proposal

## Why

chess-tutor has a database and a server but no games in it. Every later feature (analysis, clock insights, training) needs the user's Chess.com history stored locally with enough per-game and per-move detail to analyse it, so importing games is the next step.

## What Changes

- Migration `0002`: add `color`, `my_rating`, `opp_rating`, `opening_eco`, `played_at` to `games`; add `eval_before_cp`, `eval_after_cp`, `best_move`, `class`, `phase`, `gap_to_2nd_cp` (NULL until analysis) and `time_spent_ms` to `moves`; add `progress` to `jobs`; add a new `archives` table that records which monthly archives were fetched.
- A Chess.com client that reads the user's monthly archive list newest first, sends one request at a time with a `User-Agent` naming chess-tutor and an optional user contact, retries rate limits and server errors, skips months already fetched in full and always refetches the current month.
- A PGN importer (python-chess) that stores each standard-chess game and its moves (SAN, position before the move, clock from `[%clk]`, time spent) without overwriting games already stored.
- A new optional setting `contact` (`CHESS_TUTOR_CONTACT`) used in the `User-Agent`.
- Entry points: `chess-tutor sync` (foreground, one line per month and a summary), `POST /sync` (starts a background sync job, idempotent while one runs) and `GET /jobs/{id}` (status, error, progress).

Out of scope: engine analysis and anything that fills the analysis columns, move classification, phase detection, ECO opening names, any web UI, game sources other than Chess.com, scheduled or automatic syncs, and variants (Chess960 and others are skipped).

## Capabilities

### New Capabilities
- `game-import`: importing the user's games from Chess.com into the local database: archive selection, HTTP etiquette and errors, PGN parsing into games and moves, idempotent re-imports and the progress report of a sync.

### Modified Capabilities
- `local-database`: adds the requirements for the game/move detail columns, the `archives` table and job progress (migration 0002).
- `app-config`: the settings sources requirement gains `CHESS_TUTOR_CONTACT` / `contact`.
- `local-server`: the command line gains `sync`; new `POST /sync` and `GET /jobs/{id}` endpoints.

## Impact

- Code: `src/chess_tutor/migrations/0002_import.sql`, `src/chess_tutor/sync/` (client, parser, importer), `src/chess_tutor/config.py`, `src/chess_tutor/cli.py`, `src/chess_tutor/api/app.py`.
- Config and docs: `config.example.toml`, `README.md`.
- Tests: new tests for the client (mocked HTTP via `httpx.MockTransport`), parser and importer (PGN fixtures), endpoints and CLI; `tests/test_api.py`, `tests/test_db.py` and `tests/test_cli.py` assume schema version 1 and are updated to the latest version.
- Dependencies: none new (`httpx` and `python-chess` are already declared).
- External: read-only calls to the public Chess.com API (`api.chess.com/pub/player/{user}/games/archives` and each monthly archive URL).
- Prototype and data model: `explore/import-games/notes.md`.
