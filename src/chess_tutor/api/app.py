from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from chess_tutor.config import Settings
from chess_tutor.db import connect, migrate, schema_version

WEB_DIR = Path(__file__).resolve().parents[3] / "web"


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        conn = connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        yield

    app = FastAPI(title="chess-tutor", lifespan=lifespan)
    app.state.settings = settings

    @app.get("/health")
    def health() -> dict:
        conn = connect(settings.db_path)
        try:
            version = schema_version(conn)
        finally:
            conn.close()
        stockfish = settings.stockfish_path
        return {
            "status": "ok",
            "schema_version": version,
            "stockfish_found": bool(stockfish) and Path(stockfish).is_file(),
        }

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
