import json
import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from chess_tutor.api.app import create_app
from chess_tutor.config import Settings
from chess_tutor.db import connect, migrate
from chess_tutor.sync.client import UnknownUserError

FIXTURE = Path(__file__).parent / "fixtures" / "chesscom" / "month.json"
MONTH_URL = "https://api.chess.com/pub/player/alice/games/2024/01"


def _settings(tmp_path: Path, username: str = "alice") -> Settings:
    return Settings(username=username, stockfish_path="", db_path=tmp_path / "t.sqlite")


class FakeClient:
    def __init__(self, block: threading.Event | None = None):
        self.block = block
        self.games = json.loads(FIXTURE.read_text())["games"]

    def archives(self) -> list[str]:
        if self.block is not None:
            self.block.wait(timeout=10)
        return [MONTH_URL]

    def month(self, month_url: str) -> list[dict]:
        return self.games


class UnknownUserClient:
    def archives(self) -> list[str]:
        raise UnknownUserError("alice")

    def month(self, month_url: str) -> list[dict]:
        raise AssertionError("not reached")


def _wait_finished(client: TestClient, job_id: int, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        body = client.get(f"/jobs/{job_id}").json()
        if body["status"] in ("done", "failed"):
            return body
        assert time.monotonic() < deadline, f"job still {body['status']}"
        time.sleep(0.02)


def _job_count(settings: Settings) -> int:
    conn = connect(settings.db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    finally:
        conn.close()


def test_sync_job_reaches_done_with_progress(tmp_path: Path):
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        app.state.client_factory = lambda s: FakeClient()
        response = client.post("/sync")
        assert response.status_code == 202
        job_id = response.json()["job_id"]
        body = _wait_finished(client, job_id)
    assert body["id"] == job_id
    assert body["kind"] == "sync"
    assert body["status"] == "done"
    assert body["error"] is None
    assert body["progress"] == {"months_done": 1, "months_total": 1, "games_new": 2}


def test_second_post_while_running_returns_same_id(tmp_path: Path):
    app = create_app(_settings(tmp_path))
    release = threading.Event()
    with TestClient(app) as client:
        app.state.client_factory = lambda s: FakeClient(block=release)
        try:
            first = client.post("/sync")
            second = client.post("/sync")
            assert first.status_code == second.status_code == 202
            assert first.json()["job_id"] == second.json()["job_id"]
        finally:
            release.set()
        assert _wait_finished(client, first.json()["job_id"])["status"] == "done"


def test_empty_username_returns_400_and_no_job(tmp_path: Path):
    settings = _settings(tmp_path, username="")
    with TestClient(create_app(settings)) as client:
        response = client.post("/sync")
    assert response.status_code == 400
    assert "no username configured" in response.json()["detail"]
    assert _job_count(settings) == 0


def test_unknown_job_id_returns_404(tmp_path: Path):
    with TestClient(create_app(_settings(tmp_path))) as client:
        assert client.get("/jobs/999").status_code == 404


def test_running_job_is_failed_on_startup_and_new_post_creates_new_job(tmp_path: Path):
    settings = _settings(tmp_path)
    conn = connect(settings.db_path)
    migrate(conn)
    stale_id = conn.execute(
        "INSERT INTO jobs (kind, status, created_at, updated_at) "
        "VALUES ('sync', 'running', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"
    ).lastrowid
    conn.commit()
    conn.close()

    app = create_app(settings)
    with TestClient(app) as client:
        stale = client.get(f"/jobs/{stale_id}").json()
        assert stale["status"] == "failed"
        assert stale["error"] == "interrupted"

        app.state.client_factory = lambda s: FakeClient()
        new_id = client.post("/sync").json()["job_id"]
        assert new_id != stale_id
        assert _wait_finished(client, new_id)["status"] == "done"


def test_unknown_user_fails_job_with_message(tmp_path: Path):
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        app.state.client_factory = lambda s: UnknownUserClient()
        job_id = client.post("/sync").json()["job_id"]
        body = _wait_finished(client, job_id)
    assert body["status"] == "failed"
    assert body["error"] == "unknown Chess.com user: alice"
