# Tasks

## 1. Benchmark script: sample and engine run

- [x] 1.1 Create `explore/engine-benchmark/bench.py` with argument parsing (`--games` default 5, `--nodes` default `100000,250000,500000,1000000`, `--workers` default 2, `--yes`, `--report`) and sample loading: `load_settings()`, `db.connect(db_path)`, the most recent `--games` games with `time_class = 'rapid'`, positions from `moves.fen_before` with `ply > 10`. Exit with a message naming `chess-tutor sync` when there are no rapid games, and naming `stockfish_path` when it is empty or not executable. Done when `uv run python explore/engine-benchmark/bench.py --help` works and a run with an empty database prints the sync message. (design: Sample)
- [x] 1.2 Add the engine runner to `bench.py`: one `SimpleEngine` per worker with `Threads=1`, `Hash=64`, `MultiPV=2`; analyse a list of positions at `Limit(nodes=N)` and return per position the best move, the scores of the 1st and 2nd lines (mate clamped) and elapsed seconds; quit engines on exit. Print a `nice` hint when the process is not niced. Done when analysing 3 positions at 100k prints their best moves. (design: Engine settings)
- [x] 1.3 Add the warm-up and confirmation: 10 positions at the largest N, measured nodes/s, projected full-run time; if over ~5 min, offer to drop to 3 games or skip the largest N; `--yes` skips the prompt. Done when a run prints the projection and waits for an answer. (design: Warm-up and confirmation)

## 2. Benchmark script: results and report

- [x] 2.1 Write results per game and N as JSON lines to `explore/engine-benchmark/results.jsonl` (game id, N, positions, seconds, per-position best move and 1st/2nd scores); handle Ctrl-C by stopping the engines and keeping what was written. Done when interrupting a run leaves complete lines for the finished games. (design: Output)
- [x] 2.2 Add the report, built from `results.jsonl` (also via `--report` without running the engine): per N, s/position, s/game, best-move agreement with the largest N (%) and median gap-to-2nd difference (cp). Done when `--report` on a partial file prints the table. (design: Report)
- [x] 2.3 Add the projection and suggestion to the report: number of rapid games in the last 30 days from the database, projected time at 1, 2 and 4 workers per N, and the suggested N by the choice rule (or a narrower first batch when none fits). Done when the report ends with the projection table and a one-line suggestion. (design: Report, Choice rule)

## 3. QA and verification

- [x] 3.1 Run `uv run ruff check explore/engine-benchmark && uv run ruff format --check explore/engine-benchmark` and `uv run pytest`; confirm nothing under `src/` or `tests/` changed (`git status`).
- [x] 3.2 With Stockfish installed, `config.toml` set and one `chess-tutor sync` done, run the benchmark niced on an idle machine with 5 rapid games; check that the warm-up projection is close to the actual run time and the machine stays usable.
- [x] 3.3 Run `bench.py --report` and check the numbers by hand for one game (positions × s/position ≈ s/game, agreement counted against the largest N).
- [x] 3.4 Write the results table, the chosen node limit and the first-batch window (last month or narrower) into `explore/engine-benchmark/notes.md`, flagging it if 500k vs 1M agreement is low; confirm it with the user.
- [x] 3.5 Run `openspec validate engine-benchmark --strict`.
