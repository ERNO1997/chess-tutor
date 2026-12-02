import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from chess_tutor.db import connect, migrate
from chess_tutor.sync.client import FetchError, UnknownUserError
from chess_tutor.sync.importer import run_sync

FIXTURE = Path(__file__).parent / "fixtures" / "chesscom" / "month.json"
BASE = "https://api.chess.com/pub/player/alice/games"
RAPID_ID = "aaaaaaaa-0000-0000-0000-000000000001"


def url(ym: str) -> str:
    return f"{BASE}/{ym.replace('-', '/')}"


class FakeClient:
    def __init__(self, months: dict[str, list[dict]], fail: set[str] = frozenset()):
        self.months = months  # url -> games
        self.fail = fail
        self.requested: list[str] = []

    def archives(self) -> list[str]:
        return list(reversed(self.months))  # newest first, as the real client

    def month(self, month_url: str) -> list[dict]:
        self.requested.append(month_url)
        if month_url in self.fail:
            raise FetchError(f"failed: {month_url}")
        return self.months[month_url]


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "db.sqlite")
    migrate(c)
    yield c
    c.close()


@pytest.fixture
def fixture_games():
    return json.loads(FIXTURE.read_text())["games"]


def record(conn, ym: str, fetched_at: str) -> None:
    conn.execute(
        "INSERT INTO archives (url, year_month, fetched_at, game_count) VALUES (?, ?, ?, 0)",
        (url(ym), ym, fetched_at),
    )


def at(day: str) -> datetime:
    return datetime.fromisoformat(day).replace(tzinfo=UTC)


# --- selection ---


def test_empty_archive_list(conn):
    result = run_sync(conn, FakeClient({}), "alice", now=at("2026-12-02"))
    assert (result.months_done, result.months_total, result.games_new) == (0, 0, 0)
    assert result.failed_months == []


def test_past_month_fetched_after_its_end_is_skipped(conn):
    record(conn, "2026-10", "2026-11-03T00:00:00Z")
    client = FakeClient({url("2026-10"): []})
    result = run_sync(conn, client, "alice", now=at("2026-12-02"))
    assert client.requested == []
    assert result.months_total == 0


def test_current_month_is_refetched(conn):
    record(conn, "2026-12", "2026-12-10T00:00:00Z")
    client = FakeClient({url("2026-12"): []})
    run_sync(conn, client, "alice", now=at("2026-12-15"))
    assert client.requested == [url("2026-12")]


def test_month_fetched_before_its_end_is_refetched(conn):
    record(conn, "2026-11", "2026-11-30T23:00:00Z")
    client = FakeClient({url("2026-11"): []})
    run_sync(conn, client, "alice", now=at("2026-12-02"))
    assert client.requested == [url("2026-11")]


def test_newest_first_and_total_excludes_skipped(conn):
    record(conn, "2026-09", "2026-10-01T00:00:00Z")
    client = FakeClient({url(ym): [] for ym in ("2026-09", "2026-10", "2026-11", "2026-12")})
    result = run_sync(conn, client, "alice", now=at("2026-12-02"))
    assert client.requested == [url("2026-12"), url("2026-11"), url("2026-10")]
    assert result.months_total == 3
    assert result.months_done == 3


def test_fetched_month_is_recorded(conn):
    client = FakeClient({url("2026-11"): []})
    run_sync(conn, client, "alice", now=at("2026-12-02"))
    row = conn.execute("SELECT * FROM archives").fetchone()
    assert (row["url"], row["year_month"], row["fetched_at"]) == (
        url("2026-11"),
        "2026-11",
        "2026-12-02T00:00:00Z",
    )
    # Fetched after November ended: the next sync skips it.
    client.requested.clear()
    run_sync(conn, client, "alice", now=at("2026-12-03"))
    assert client.requested == []


# --- storage ---


def test_stores_standard_games_only(conn, fixture_games):
    client = FakeClient({url("2026-11"): fixture_games})
    result = run_sync(conn, client, "alice", now=at("2026-12-02"))
    ids = {r["id"] for r in conn.execute("SELECT id FROM games")}
    standard = {g["uuid"] for g in fixture_games if g["rules"] == "chess"}
    assert ids == standard
    assert result.games_new == len(standard)
    game = conn.execute("SELECT * FROM games WHERE id = ?", (RAPID_ID,)).fetchone()
    assert game["color"] == "black"
    assert game["played_at"] is not None
    assert game["imported_at"] == "2026-12-02T00:00:00Z"
    plies = conn.execute("SELECT COUNT(*) FROM moves WHERE game_id = ?", (RAPID_ID,)).fetchone()[0]
    assert plies > 0
    archive = conn.execute("SELECT game_count FROM archives").fetchone()
    assert archive["game_count"] == len(standard)


def test_refetch_keeps_analysis_and_does_not_duplicate(conn, fixture_games):
    client = FakeClient({url("2026-12"): fixture_games})
    run_sync(conn, client, "alice", now=at("2026-12-02"))
    conn.execute("UPDATE moves SET eval_before_cp = 42 WHERE game_id = ? AND ply = 1", (RAPID_ID,))
    games_before = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    moves_before = conn.execute("SELECT COUNT(*) FROM moves").fetchone()[0]

    result = run_sync(conn, client, "alice", now=at("2026-12-20"))

    assert client.requested == [url("2026-12"), url("2026-12")]
    assert result.games_new == 0
    assert conn.execute("SELECT COUNT(*) FROM games").fetchone()[0] == games_before
    assert conn.execute("SELECT COUNT(*) FROM moves").fetchone()[0] == moves_before
    ev = conn.execute(
        "SELECT eval_before_cp FROM moves WHERE game_id = ? AND ply = 1", (RAPID_ID,)
    ).fetchone()[0]
    assert ev == 42


def test_failing_middle_month_is_not_recorded(conn, fixture_games):
    first = [g for g in fixture_games if g["uuid"] == RAPID_ID]
    third = [g for g in fixture_games if g["uuid"] != RAPID_ID]
    client = FakeClient(
        {url("2026-10"): third, url("2026-11"): [], url("2026-12"): first},
        fail={url("2026-11")},
    )
    result = run_sync(conn, client, "alice", now=at("2026-12-02"))

    assert result.failed_months == ["2026-11"]
    assert result.months_done == 3
    recorded = {r["year_month"] for r in conn.execute("SELECT year_month FROM archives")}
    assert recorded == {"2026-12", "2026-10"}
    ids = {r["id"] for r in conn.execute("SELECT id FROM games")}
    assert RAPID_ID in ids
    assert len(ids) == 2  # the rapid game and the daily game; Chess960 skipped


def test_unparseable_month_rolls_back(conn, fixture_games):
    good = fixture_games[0]
    client = FakeClient({url("2026-11"): [good, {"rules": "chess"}]})  # second lacks uuid
    result = run_sync(conn, client, "alice", now=at("2026-12-02"))
    assert result.failed_months == ["2026-11"]
    assert conn.execute("SELECT COUNT(*) FROM games").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM archives").fetchone()[0] == 0


def test_progress_after_each_month(conn, fixture_games):
    rapid = [g for g in fixture_games if g["uuid"] == RAPID_ID]
    others = [g for g in fixture_games if g["uuid"] != RAPID_ID]
    client = FakeClient({url("2026-10"): [], url("2026-11"): others, url("2026-12"): rapid})
    seen = []
    run_sync(conn, client, "alice", on_progress=seen.append, now=at("2026-12-02"))
    assert [
        (p.year_month, p.month_games_new, p.months_done, p.months_total, p.games_new) for p in seen
    ] == [
        ("2026-12", 1, 1, 3, 1),
        ("2026-11", 1, 2, 3, 2),
        ("2026-10", 0, 3, 3, 2),
    ]
    assert not any(p.failed for p in seen)


def test_unknown_user_propagates(conn):
    class Unknown(FakeClient):
        def archives(self):
            raise UnknownUserError("ghost")

    with pytest.raises(UnknownUserError):
        run_sync(conn, Unknown({}), "ghost", now=at("2026-12-02"))
    assert conn.execute("SELECT COUNT(*) FROM archives").fetchone()[0] == 0
