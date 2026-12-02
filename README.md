# chess-tutor

A local chess tutor: sync your games, analyse them with Stockfish and train on your mistakes.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python 3.12+ is managed by uv)
- Stockfish (optional for now; `/health` reports whether it was found):
  - macOS: `brew install stockfish`
  - Debian/Ubuntu: `sudo apt install stockfish`
  - Windows: download from https://stockfishchess.org/download/ and note the path to the executable

## Setup

```sh
cp config.example.toml config.toml   # then set username and stockfish_path
uv sync
uv run chess-tutor init-db
```

Settings come from environment variables (`CHESS_TUTOR_USERNAME`, `CHESS_TUTOR_STOCKFISH`, `CHESS_TUTOR_DB`, `CHESS_TUTOR_CONTACT`), then `config.toml`, then defaults. See `config.example.toml`.

The optional `contact` setting (an email or URL, or `CHESS_TUTOR_CONTACT`) is sent in the User-Agent of requests to the Chess.com API so they can reach you about your traffic.

## Run

```sh
uv run chess-tutor serve              # http://127.0.0.1:8000 (local only; --port to change)
curl 127.0.0.1:8000/health
```

## Import games

Import your Chess.com games (the configured `username`) in the foreground; it prints one line per month and a summary, and exits non-zero if the user is unknown or a month fails:

```sh
uv run chess-tutor sync
```

Or, with the server running, start a background sync and poll its job:

```sh
curl -X POST 127.0.0.1:8000/sync          # 202 {"job_id": 1}
curl 127.0.0.1:8000/jobs/1                # status and progress: months_done, months_total, games_new
```

## Test

```sh
uv run pytest
```
