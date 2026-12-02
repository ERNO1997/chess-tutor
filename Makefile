.PHONY: sync bench bench-report

# Import your Chess.com games into the local database (reads config.toml)
sync:
	uv run chess-tutor sync

# Time Stockfish on recent rapid games (explore/engine-benchmark)
bench:
	nice -n 10 uv run python explore/engine-benchmark/bench.py

# Print the benchmark report from results.jsonl without running the engine
bench-report:
	uv run python explore/engine-benchmark/bench.py --report
