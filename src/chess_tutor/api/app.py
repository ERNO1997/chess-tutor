import json
import sqlite3
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from chess_tutor.config import Settings
from chess_tutor.db import connect, migrate, schema_version
from chess_tutor.sync.client import ChessComClient
from chess_tutor.sync.importer import SyncProgress, run_sync

WEB_DIR = Path(__file__).resolve().parents[3] / "web"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def default_client_factory(settings: Settings) -> ChessComClient:
    """Build the Chess.com client for a server sync; tests replace it on app.state."""
    return ChessComClient(settings.username, contact=settings.contact)


def _fail_interrupted_jobs(conn: sqlite3.Connection) -> None:
    conn.execute(
        "UPDATE jobs SET status = 'failed', error = 'interrupted', updated_at = ? "
        "WHERE status IN ('queued', 'running')",
        (_now(),),
    )


def _set_job(conn: sqlite3.Connection, job_id: int, **fields: object) -> None:
    fields["updated_at"] = _now()
    assignments = ", ".join(f"{name} = ?" for name in fields)
    conn.execute(f"UPDATE jobs SET {assignments} WHERE id = ?", (*fields.values(), job_id))


def _run_sync_job(
    settings: Settings, client_factory: Callable[[Settings], object], job_id: int
) -> None:
    conn = connect(settings.db_path)
    try:
        _set_job(conn, job_id, status="running")

        def on_progress(p: SyncProgress) -> None:
            progress = {
                "months_done": p.months_done,
                "months_total": p.months_total,
                "games_new": p.games_new,
            }
            _set_job(conn, job_id, progress=json.dumps(progress))

        try:
            client = client_factory(settings)
            try:
                result = run_sync(conn, client, settings.username, on_progress=on_progress)
            finally:
                close = getattr(client, "close", None)
                if close is not None:
                    close()
        except Exception as exc:  # noqa: BLE001 - any failure ends the job
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            _set_job(conn, job_id, status="failed", error=str(exc) or type(exc).__name__)
            return
        final = json.dumps(
            {
                "months_done": result.months_done,
                "months_total": result.months_total,
                "games_new": result.games_new,
            }
        )
        if result.failed_months:
            error = "failed months: " + ", ".join(result.failed_months)
            _set_job(conn, job_id, status="failed", error=error, progress=final)
        else:
            _set_job(conn, job_id, status="done", error=None, progress=final)
    finally:
        conn.close()


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        conn = connect(settings.db_path)
        try:
            migrate(conn)
            _fail_interrupted_jobs(conn)
        finally:
            conn.close()
        yield

    app = FastAPI(title="chess-tutor", lifespan=lifespan)
    app.state.settings = settings
    app.state.client_factory = default_client_factory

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

    @app.post("/sync", status_code=202)
    def start_sync() -> dict:
        if not settings.username:
            raise HTTPException(
                status_code=400,
                detail="no username configured; set `username` in config.toml "
                "or CHESS_TUTOR_USERNAME",
            )
        conn = connect(settings.db_path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT id FROM jobs WHERE kind = 'sync' AND status IN ('queued', 'running') "
                    "ORDER BY id LIMIT 1"
                ).fetchone()
                if row is not None:
                    conn.execute("COMMIT")
                    return {"job_id": row[0]}
                now = _now()
                job_id = conn.execute(
                    "INSERT INTO jobs (kind, status, created_at, updated_at) "
                    "VALUES ('sync', 'queued', ?, ?)",
                    (now, now),
                ).lastrowid
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        finally:
            conn.close()
        threading.Thread(
            target=_run_sync_job,
            args=(settings, app.state.client_factory, job_id),
            name=f"sync-job-{job_id}",
            daemon=True,
        ).start()
        return {"job_id": job_id}

    @app.get("/jobs/{job_id}")
    def get_job(job_id: int) -> dict:
        conn = connect(settings.db_path)
        try:
            row = conn.execute(
                "SELECT id, kind, status, error, progress FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            raise HTTPException(status_code=404, detail=f"job {job_id} not found")
        job_id_, kind, status, error, progress = row
        return {
            "id": job_id_,
            "kind": kind,
            "status": status,
            "error": error,
            "progress": json.loads(progress) if progress else None,
        }

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
