# Exploration notes: import-games

Date: 2026-12-02 · Model used: sonnet · Planned OpenSpec change: import-games

## Decision
Import every Chess.com month and time class into SQLite; never queue analysis. Migration 0002 adds to `games` color, my_rating, opp_rating, opening_eco, played_at (start time, UTC); to `moves` eval_before_cp, eval_after_cp, best_move, class, phase, gap_to_2nd_cp (all NULL until analysis) and time_spent_ms (computed at import: clock diff plus increment); and a new table `archives(url PK, year_month, fetched_at, game_count)`. Client: archives newest first, one request at a time, User-Agent `chess-tutor/0.1 (+<contact>)` from a new optional setting `contact` (CHESS_TUTOR_CONTACT, in config.example.toml). Skip a month only if `fetched_at` is at or after the start of the next month (covers the current month and month rollover); retry 429/5xx 3 times with backoff; 404 on the archive list fails with 'unknown Chess.com user'; a failed month is not recorded. Parser (python-chess): games plus moves (san, fen_before, clock_ms from [%clk]); skip variants (rules != chess); color and ratings by case-insensitive username match; `INSERT OR IGNORE` by uuid so re-imports never wipe analysis. Entry points: `chess-tutor sync` (foreground, one line per month and a summary); `POST /sync` returns 202 with a jobs row id (kind 'sync'), returns the running job id if one is already running, and 400 if no username; `GET /jobs/{id}` returns status, error and progress (months_done, months_total, games_new).

Specs: local-database, app-config, local-server (modified); game-import (new). Out of scope: analysis, classification, phase detection, ECO names, any UI, other sources.

## Discarded alternatives (and why)
- Import only a window or rapid only: storage is cheap; rapid-first belongs to the analysis queue and UI filters.
- Track fetched months in `cache`: mixes engine cache with sync state.
- Hardcoded User-Agent contact: the public repo would point to the project, not the user running it.
- 409 on concurrent POST /sync: returning the running job id is idempotent and simpler for the UI.
- Splitting the migration into its own change: schema-only work with nothing to test end to end.

## Open questions
- Backoff timings and HTTP timeouts: settle in design.md.

## Artifacts
- Viability, architecture and data model: https://claude.ai/artifact/NnMf5XGHnSUpx31ZEScx75
- Related exploration: `explore/chess-tutor/notes.md`

## Next step
`/opsx:propose import-games` in a new session, reading this file.
