from pathlib import Path

import pytest

from chess_tutor import cli


@pytest.fixture
def cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for var in ("CHESS_TUTOR_USERNAME", "CHESS_TUTOR_STOCKFISH", "CHESS_TUTOR_DB"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_init_db_creates_db_and_prints_version(cwd: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["init-db"]) == 0
    assert (cwd / "chess-tutor.sqlite").is_file()
    assert "1" in capsys.readouterr().out


def test_unknown_subcommand_exits_nonzero_with_usage(cwd: Path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        cli.main(["bogus"])
    assert exc.value.code != 0
    assert "usage" in capsys.readouterr().err.lower()


def test_serve_binds_localhost_on_given_port(cwd: Path, monkeypatch: pytest.MonkeyPatch):
    import uvicorn

    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: calls.append(kwargs))
    assert cli.main(["serve", "--port", "9123"]) == 0
    assert calls == [{"host": "127.0.0.1", "port": 9123}]
