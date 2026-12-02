"""Archive selection and storage of Chess.com months into the local database."""

import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from chess_tutor.sync.client import FetchError, UnknownUserError
from chess_tutor.sync.parser import GameRow, parse_game

_YEAR_MONTH = re.compile(r"/(\d{4})/(\d{2})/?$")


class ArchiveClient(Protocol):
    def archives(self) -> list[str]: ...

    def month(self, url: str) -> list[dict]: ...


@dataclass
class SyncResult:
    months_done: int = 0
    months_total: int = 0
    games_new: int = 0
    failed_months: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SyncProgress:
    """Sent to `on_progress` after each processed month (failed ones included)."""

    year_month: str
    month_games_new: int
    failed: bool
    months_done: int
    months_total: int
    games_new: int


ProgressCallback = Callable[[SyncProgress], None]


def year_month(url: str) -> str:
    match = _YEAR_MONTH.search(url)
    if not match:
        raise ValueError(f"not a monthly archive URL: {url}")
    return f"{match.group(1)}-{match.group(2)}"


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _next_month_start(ym: str) -> datetime:
    year, month = (int(part) for part in ym.split("-"))
    if month == 12:
        return datetime(year + 1, 1, 1, tzinfo=UTC)
    return datetime(year, month + 1, 1, tzinfo=UTC)


def _is_complete(fetched_at: str | None, ym: str) -> bool:
    return fetched_at is not None and _parse_iso(fetched_at) >= _next_month_start(ym)


def select_months(conn: sqlite3.Connection, urls: list[str]) -> list[tuple[str, str]]:
    """(url, year_month) pairs to fetch, newest first, skipping completed months."""
    fetched = {
        row["url"]: row["fetched_at"]
        for row in conn.execute("SELECT url, fetched_at FROM archives")
    }
    months = [(url, year_month(url)) for url in urls]
    months.sort(key=lambda pair: pair[1], reverse=True)
    return [(url, ym) for url, ym in months if not _is_complete(fetched.get(url), ym)]


def _store_month(
    conn: sqlite3.Connection, url: str, ym: str, rows: list[GameRow], now: datetime
) -> int:
    """Insert one month's games and moves and record the archive, in one transaction."""
    imported_at = _iso(now)
    new = 0
    conn.execute("BEGIN")
    try:
        for row in rows:
            cursor = conn.execute(
                "INSERT OR IGNORE INTO games (id, url, time_class, time_control, white, black, result,"
                " end_time, pgn, imported_at, color, my_rating, opp_rating, opening_eco, played_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    row.id,
                    row.url,
                    row.time_class,
                    row.time_control,
                    row.white,
                    row.black,
                    row.result,
                    row.end_time,
                    row.pgn,
                    imported_at,
                    row.color,
                    row.my_rating,
                    row.opp_rating,
                    row.opening_eco,
                    row.played_at,
                ),
            )
            new += cursor.rowcount
            conn.executemany(
                "INSERT OR IGNORE INTO moves (game_id, ply, san, fen_before, clock_ms, time_spent_ms)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (row.id, m.ply, m.san, m.fen_before, m.clock_ms, m.time_spent_ms)
                    for m in row.moves
                ],
            )
        conn.execute(
            "INSERT INTO archives (url, year_month, fetched_at, game_count) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(url) DO UPDATE SET year_month = excluded.year_month,"
            " fetched_at = excluded.fetched_at, game_count = excluded.game_count",
            (url, ym, imported_at, len(rows)),
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return new


def run_sync(
    conn: sqlite3.Connection,
    client: ArchiveClient,
    username: str,
    on_progress: ProgressCallback | None = None,
    now: datetime | None = None,
) -> SyncResult:
    """Import the user's archives newest first; `UnknownUserError` propagates.

    A month that cannot be fetched, parsed or stored is listed in `failed_months`
    and left unrecorded so the next sync retries it.
    """
    now = now or datetime.now(UTC)
    months = select_months(conn, client.archives())
    result = SyncResult(months_total=len(months))
    for url, ym in months:
        month_new = 0
        failed = False
        try:
            games = client.month(url)
            rows = [row for game in games if (row := parse_game(game, username)) is not None]
            month_new = _store_month(conn, url, ym, rows, now)
        except UnknownUserError:
            raise
        except (FetchError, sqlite3.Error, ValueError, KeyError, TypeError):
            failed = True
            result.failed_months.append(ym)
        result.months_done += 1
        result.games_new += month_new
        if on_progress:
            on_progress(
                SyncProgress(
                    ym, month_new, failed, result.months_done, result.months_total, result.games_new
                )
            )
    return result
