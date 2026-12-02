from pathlib import Path

import pytest

from chess_tutor import cli


@pytest.fixture
def cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for var in (
        "CHESS_TUTOR_USERNAME",
        "CHESS_TUTOR_STOCKFISH",
        "CHESS_TUTOR_DB",
        "CHESS_TUTOR_CONTACT",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_init_db_creates_db_and_prints_version(cwd: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["init-db"]) == 0
    assert (cwd / "chess-tutor.sqlite").is_file()
    assert "2" in capsys.readouterr().out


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


# --- sync ---

FIXTURE = Path(__file__).parent / "fixtures" / "chesscom" / "month.json"
BASE = "https://api.chess.com/pub/player/alice/games"


class FakeClient:
    def __init__(self, months: dict[str, list[dict]], unknown: bool = False):
        self.months = months  # url -> games
        self.unknown = unknown
        self.closed = False

    def archives(self) -> list[str]:
        if self.unknown:
            from chess_tutor.sync.client import UnknownUserError

            raise UnknownUserError("alice")
        return list(reversed(self.months))

    def month(self, month_url: str) -> list[dict]:
        return self.months[month_url]

    def close(self) -> None:
        self.closed = True


def use_client(monkeypatch: pytest.MonkeyPatch, client: FakeClient) -> None:
    monkeypatch.setattr(cli, "make_client", lambda settings: client)


def test_sync_prints_months_and_summary(
    cwd: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    import json

    games = json.loads(FIXTURE.read_text())["games"]
    monkeypatch.setenv("CHESS_TUTOR_USERNAME", "alice")
    client = FakeClient({f"{BASE}/2024/01": games, f"{BASE}/2024/02": []})
    use_client(monkeypatch, client)

    assert cli.main(["sync"]) == 0
    out = capsys.readouterr().out.splitlines()
    month_lines = [line for line in out if line.startswith("2024-")]
    assert len(month_lines) == 2
    assert "2024-02: 0 new games" in month_lines
    assert any(line.startswith("2024-01: ") and line.endswith(" new games") for line in month_lines)
    assert "new games" in out[-1] and "2 of 2 months" in out[-1]
    assert client.closed


def test_sync_without_username_names_setting(
    cwd: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    use_client(monkeypatch, FakeClient({}))
    assert cli.main(["sync"]) != 0
    assert "username" in capsys.readouterr().err


def test_sync_unknown_user_fails_with_message(
    cwd: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("CHESS_TUTOR_USERNAME", "alice")
    use_client(monkeypatch, FakeClient({}, unknown=True))
    assert cli.main(["sync"]) != 0
    assert "unknown Chess.com user: alice" in capsys.readouterr().err


def test_help_lists_subcommands(cwd: Path, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for name in ("serve", "init-db", "sync"):
        assert name in out
