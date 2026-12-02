# Design

## Context

See proposal.md - Why. The plan comes from `explore/engine-benchmark/notes.md` (decision, discarded alternatives, open question); this design does not repeat it in full. Relevant current state:

- Settings: `chess_tutor.config.load_settings()` gives `stockfish_path` and `db_path` (env, then `config.toml`, then defaults).
- Database: `chess_tutor.db.connect()`; `games` has `time_class` and `played_at`, `moves` has `game_id`, `ply`, `fen_before` (one row per ply).
- `python-chess` is already a dependency (`chess.engine.SimpleEngine.popen_uci`).

## Goals / Non-Goals

**Goals:**
- Measured seconds per position and per game at each node limit on this machine.
- A chosen node limit and first-batch window, written to the notes.

**Non-Goals:**
- Reusable code: the script may import from `chess_tutor` but nothing in `src/` changes.
- Tests for the script.

## Decisions

- **Script in `explore/engine-benchmark/bench.py`, run with `uv run python explore/engine-benchmark/bench.py`.** A spike, not a feature (a `chess-tutor bench` command was discarded in the notes).
- **Sample:** the 5 most recent games with `time_class = 'rapid'`, positions from `moves.fen_before` with `ply > 10` (about 350 positions). Fewer than 5 rapid games → use what exists and say so; none → exit with a message telling the user to run `chess-tutor sync`.
- **Engine settings:** `Threads=1`, `Hash=64` (MB) per engine, `MultiPV=2`, `Limit(nodes=N)` for N in 100k, 250k, 500k, 1M. One engine process per worker, 2 workers by default (`--workers`), positions of a game split across workers. The script re-executes itself under `nice` (or the user runs it with `nice -n 10`; the script prints a hint if not niced). Rationale: keeps the machine usable; 8 cores would block it and M1 efficiency cores skew timings.
- **Warm-up and confirmation:** analyse 10 positions at 1M, measure nodes/s, print the projected full-run time; if over ~5 min, offer to drop to 3 games or skip 1M; `--yes` skips the prompt.
- **Output:** per game and N, append a JSON line to `explore/engine-benchmark/results.jsonl` (game id, N, positions, seconds, per-position best move, score of 1st and 2nd). Ctrl-C stops cleanly and the report runs on what was written. A `--report` flag rebuilds the report from the file without running the engine.
- **Report:** per N: s/position, s/game, best-move agreement with 1M (%), median |gap_to_2nd(N) − gap_to_2nd(1M)| in centipawns (mate scores clamped). Projection: number of rapid games in the last 30 days × s/game ÷ workers for 1, 2 and 4 workers.
- **Choice rule:** smallest N with ≥ 90% best-move agreement vs 1M and last-month projection ≤ 20 min at 4 workers; if none fits, propose a narrower first batch (e.g. 2 weeks). The script prints the suggestion; the user confirms it in the notes.

## Risks / Trade-offs

- [1M itself not stable (500k vs 1M disagree a lot)] → flag it in the notes as the open question says; do not spend more CPU now.
- [Thermal throttling or other load skews timings] → run niced on an otherwise idle machine; warm-up measures real nodes/s.
- [Positions in a game are correlated] → acceptable for a timing estimate; agreement is reported per N across ~350 positions.
- [No rapid games or no Stockfish] → clear error messages naming `chess-tutor sync` or `stockfish_path`.

## Open Questions

- Whether 1M is a stable enough reference (see notes); answered by the results, does not change the tasks.
