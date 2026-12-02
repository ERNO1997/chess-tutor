# Exploration notes: engine-benchmark

Date: 2026-12-02 · Model used: sonnet · Planned OpenSpec change: engine-benchmark

## Decision
Throwaway spike, nothing in `src/`: a script `explore/engine-benchmark/bench.py` (python-chess `chess.engine`, Stockfish over UCI from `stockfish_path`) times MultiPV 2 analysis on 5 rapid games from the local DB, skipping the first 10 plies (~350 positions). Sweep `Limit(nodes=N)` for N = 100k, 250k, 500k, 1M; 1M is the stability reference. Keep the machine usable: 2 workers, `Threads=1`, fixed `Hash`, run under `nice`. A 10-position warm-up measures nodes/s, prints the projected time and asks before the full run (offer to drop to 3 games or skip 1M if over ~5 min). Results are written per game, so Ctrl-C keeps partial results. Report per N: s/position, s/game, best-move agreement and median `gap_to_2nd` difference vs 1M, plus the projection for rapid games in the last 30 days at 1, 2 and 4 workers. Pick N = smallest with >= 90% best-move agreement vs 1M and last month <= 20 min on 4 workers; if none fits, narrow the first batch (e.g. 2 weeks). Write the results table and chosen N into this file as input for the analysis change.

Prerequisites (user): `brew install stockfish`, `config.toml` with username and stockfish_path, one `chess-tutor sync`.

## Results (2026-12-02)
5 recent rapid games, 231 positions (ply > 10), MultiPV 2, 2 workers, Threads=1, Hash=64, nice -n 10 on an idle M1. Warm-up: 363,605 nodes/s per engine; projected 9m48s, actual 9m28s; machine stayed usable.

| N | s/position | s/game | best-move agreement vs 1M | median gap-to-2nd diff |
|---|---|---|---|---|
| 100,000 | 0.246 | 11.4s | 81% | 16 cp |
| 250,000 | 0.619 | 28.6s | 83% | 12 cp |
| 500,000 | 1.269 | 58.6s | 86% | 10 cp |
| 1,000,000 | 2.553 | 117.9s | 100% (reference) | 0 cp |

Projection for the 25 rapid games of the last 30 days: 1M = 49m08s at 1 worker, 24m34s at 2, 12m17s at 4 (500k: 6m06s at 4).

**Chosen node limit: N = 1,000,000.** First batch: last month (about 12 minutes at 4 workers), no need to narrow it.

**Flag:** no N below 1M reaches the 90% agreement target (500k vs 1M is only 86%). 1M wins by being the reference, so its own stability is unproven; the small gap differences (10 cp at 500k) suggest most disagreements are between near-equal moves. Open question kept, no more CPU spent now.

## Discarded alternatives (and why)
- Committed `chess-tutor bench` command: a feature with specs and tests for what is a one-off measurement.
- Separate deep reference search (e.g. 5M+ nodes): too much CPU; 1M is enough to choose among lower N.
- Using all 8 cores: blocks the machine; M1 efficiency cores also skew per-worker timings.

## Open questions
- If 500k vs 1M still disagree a lot, is 1M itself stable enough? Flag it, do not spend more CPU now.

## Artifacts
- Viability and analysis pipeline estimate: https://claude.ai/artifact/NnMf5XGHnSUpx31ZEScx75
- Related: `explore/chess-tutor/notes.md`, `explore/archive/2026-12-02-import-games/notes.md`

## Next step
`/opsx:propose engine-benchmark` in a new session, reading this file.
