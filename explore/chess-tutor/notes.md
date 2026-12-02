# Exploration notes: chess-tutor

Date: 2026-11-05 · Model used: sonnet · Planned OpenSpec change: chess-tutor-mvp

## Decision
Build a local, personal app (public on GitHub later) that imports Chess.com games and analyzes them with a user-installed Stockfish. Goal is 2000 in rapid; blitz and bullet should follow. MVP is rapid-first, last 30 days first: import, game review with eval graph and clock overlay, blunder rate vs. clock, criticality vs. time spent. Recommended stack: Python (python-chess), SQLite, FastAPI, static web UI with chessground.

## Discarded alternatives (and why)
- Web app with WASM Stockfish: slower, IndexedDB storage, hosting and GPL obligations.
- Bundling the Stockfish binary: GPLv3 would apply to the repo; use UCI to a user-installed binary instead.
- Redis or Celery job queue: overkill for one user; a jobs table in SQLite is enough.
- Blitz-first MVP: the goal is 2000 rapid, and the clock analyses work on rapid too.
- Fixed-depth search: unpredictable time per position; use a node budget with MultiPV 2.
- LLM coach in the MVP: unreliable at chess unless fed engine output; phase 3.

## Open questions
- Python or TypeScript? (Python recommended, not yet confirmed.)
- Analysis time is an estimate (30-40 s per game on one core): benchmark before committing to the MVP window.

## Artifacts
- Viability, architecture and UI/UX: https://claude.ai/artifact/NnMf5XGHnSUpx31ZEScx75

## Next step
`/opsx:propose chess-tutor-mvp` in a new session, reading this file.
