from pathlib import Path

from fastapi.testclient import TestClient

from chess_tutor.api.app import create_app
from chess_tutor.config import Settings


def _settings(tmp_path: Path, stockfish_path: str = "") -> Settings:
    return Settings(username="", stockfish_path=stockfish_path, db_path=tmp_path / "t.sqlite")


def test_health_ok(tmp_path: Path):
    with TestClient(create_app(_settings(tmp_path))) as client:
        response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["schema_version"] == 1


def test_stockfish_found_false_for_empty_and_missing(tmp_path: Path):
    for path in ("", str(tmp_path / "missing")):
        with TestClient(create_app(_settings(tmp_path, path))) as client:
            assert client.get("/health").json()["stockfish_found"] is False


def test_stockfish_found_true_for_existing_file(tmp_path: Path):
    binary = tmp_path / "stockfish"
    binary.write_text("")
    with TestClient(create_app(_settings(tmp_path, str(binary)))) as client:
        assert client.get("/health").json()["stockfish_found"] is True


def test_root_serves_placeholder_page(tmp_path: Path):
    with TestClient(create_app(_settings(tmp_path))) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "<title>chess-tutor</title>" in response.text


def test_database_created_on_startup(tmp_path: Path):
    settings = _settings(tmp_path)
    assert not settings.db_path.exists()
    with TestClient(create_app(settings)):
        assert settings.db_path.is_file()
