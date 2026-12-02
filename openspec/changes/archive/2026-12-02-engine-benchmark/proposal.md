# Proposal

## Why

The analysis pipeline estimate (30–40 s per rapid game, see the artifact linked in `explore/engine-benchmark/notes.md`) is a guess. Before building the analysis change on it we need a measured Stockfish node limit and confirmation that analysing the last month of rapid games is a reasonable first batch on this machine.

## What Changes

- Add a throwaway benchmark script `explore/engine-benchmark/bench.py` (not in `src/`, no CLI command) that analyses 5 rapid games from the local database with Stockfish, MultiPV 2, skipping the first 10 plies, at node limits 100k, 250k, 500k and 1M.
- The script runs politely (2 workers, 1 thread each, fixed hash, under `nice`), measures nodes/s on a 10-position warm-up, prints the projected run time and asks before the full run; results are written per game so Ctrl-C keeps partial results.
- It reports, per node limit: seconds per position and per game, best-move agreement and median gap-to-2nd difference against 1M, and the projected time for the last 30 days of rapid games at 1, 2 and 4 workers.
- Record the results table and the chosen node limit (and the first-batch window) in `explore/engine-benchmark/notes.md` as input for the analysis change.

## Capabilities

### New Capabilities
- None. This is a one-off measurement; no system behavior changes, so the change sets `skip_specs: true`.

### Modified Capabilities
- None.

## Out of scope

- A committed `chess-tutor bench` command, specs or tests for the script.
- Any change to `src/chess_tutor/` (analysis module, schema, settings, API).
- A deeper reference search than 1M nodes, or using all CPU cores.
- Storing evaluations in the database.

## Impact

- New files only under `explore/engine-benchmark/` (script and updated notes).
- Uses the existing `python-chess` dependency, the `stockfish_path` and `db_path` settings, and games already imported by `chess-tutor sync`.
- Requires Stockfish installed locally (`brew install stockfish`).
