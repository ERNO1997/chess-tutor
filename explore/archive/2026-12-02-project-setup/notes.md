# Exploration notes: project-setup

Date: 2026-11-18 · Model used: sonnet · Planned OpenSpec change: project-setup

## Decision
Scaffold the chess-tutor project in Python (confirmed): uv-managed pyproject with python-chess, FastAPI, uvicorn, httpx; dev deps pytest and ruff. Create src/chess_tutor/ with empty packages sync, analysis, classify, insights, training, api, plus a web/ placeholder. Add config (username, Stockfish path, DB path) from env or a git-ignored config.toml with a committed config.example.toml. Bootstrap SQLite with a connection helper and the initial versioned schema (games, moves, tags, puzzles, notes, jobs, cache). Add a FastAPI app on 127.0.0.1 with /health and a chess-tutor CLI entry point. Add tests/ with a smoke test and a PGN fixtures folder, a README (install Stockfish, set username, run), .gitignore entries for *.sqlite, *.pgn, config.toml, and point .claude/hooks/run-tests.sh at pytest.

Out of scope: sync, analysis, classification, insights, training logic, and any UI beyond the placeholder (all in chess-tutor-mvp, see explore/chess-tutor).

## Discarded alternatives (and why)
- TypeScript end to end: Python makes Stockfish over UCI trivial via python-chess and avoids a UI build step.
- Redis or Celery for jobs: a jobs table in SQLite is enough for one user.
- Bundling the Stockfish binary: GPLv3 would apply to the repo; use a user-installed binary over UCI.

## Open questions
- Which Python version floor (3.11 or 3.12)?
- Which migration approach: plain numbered SQL files or a small library?

## Artifacts
- Viability, architecture and UI/UX: https://claude.ai/artifact/NnMf5XGHnSUpx31ZEScx75
- Related exploration: `explore/chess-tutor/notes.md`

## Next step
`/opsx:propose project-setup` in a new session, reading this file.
