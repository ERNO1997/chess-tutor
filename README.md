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

Settings come from environment variables (`CHESS_TUTOR_USERNAME`, `CHESS_TUTOR_STOCKFISH`, `CHESS_TUTOR_DB`), then `config.toml`, then defaults. See `config.example.toml`.

## Run

```sh
uv run chess-tutor serve              # http://127.0.0.1:8000 (local only; --port to change)
curl 127.0.0.1:8000/health
```

## Test

```sh
uv run pytest
```
