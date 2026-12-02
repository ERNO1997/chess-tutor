"""Turn Chess.com game JSON into rows for the games and moves tables."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import UTC, datetime

import chess.pgn


@dataclass
class MoveRow:
    ply: int
    san: str
    fen_before: str
    clock_ms: int | None
    time_spent_ms: int | None


@dataclass
class GameRow:
    id: str
    url: str | None
    time_class: str | None
    time_control: str | None
    white: str | None
    black: str | None
    result: str | None
    end_time: int | None
    pgn: str | None
    color: str | None
    my_rating: int | None
    opp_rating: int | None
    opening_eco: str | None
    played_at: str | None
    moves: list[MoveRow] = field(default_factory=list)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _played_at(headers: chess.pgn.Headers, end_time: int | None) -> str | None:
    date, time = headers.get("UTCDate"), headers.get("UTCTime")
    if date and time:
        try:
            dt = datetime.strptime(f"{date} {time}", "%Y.%m.%d %H:%M:%S")
            return _iso_utc(dt.replace(tzinfo=UTC))
        except ValueError:
            pass
    if end_time is not None:
        return _iso_utc(datetime.fromtimestamp(end_time, UTC))
    return None


def _base_increment(time_control: str | None) -> tuple[int, int] | None:
    """Return (base_s, increment_s) for 'B' or 'B+I'; None for daily or unknown."""
    if not time_control or "/" in time_control:
        return None
    base, _, inc = time_control.partition("+")
    try:
        return int(base), int(inc or 0)
    except ValueError:
        return None


def _moves(game: chess.pgn.Game, time_control: str | None) -> list[MoveRow]:
    tc = _base_increment(time_control)
    prev_clock: dict[bool, int | None] = {}
    rows: list[MoveRow] = []
    board = game.board()
    for ply, node in enumerate(game.mainline(), start=1):
        move = node.move
        mover = board.turn
        fen_before = board.fen()
        san = board.san(move)
        # Daily games' [%clk] is not a remaining game clock: store no clock for them.
        clock = node.clock() if tc is not None else None
        clock_ms = round(clock * 1000) if clock is not None else None
        time_spent_ms = None
        if clock_ms is not None and tc is not None:
            base_s, inc_s = tc
            prev = prev_clock.get(mover, base_s * 1000)
            if prev is not None:
                time_spent_ms = max(0, prev - clock_ms + inc_s * 1000)
        prev_clock[mover] = clock_ms
        rows.append(MoveRow(ply, san, fen_before, clock_ms, time_spent_ms))
        board.push(move)
    return rows


def parse_game(game_json: dict, username: str) -> GameRow | None:
    """Parse one game of a monthly archive; None for non-standard rules."""
    if game_json.get("rules") != "chess":
        return None
    white = game_json.get("white") or {}
    black = game_json.get("black") or {}
    white_name, black_name = white.get("username"), black.get("username")
    pgn_text = game_json.get("pgn") or ""
    game = chess.pgn.read_game(io.StringIO(pgn_text)) if pgn_text else None
    headers = game.headers if game is not None else chess.pgn.Headers()
    end_time = game_json.get("end_time")

    user = username.lower()
    color = my_rating = opp_rating = None
    if white_name and white_name.lower() == user:
        color, my_rating, opp_rating = "white", white.get("rating"), black.get("rating")
    elif black_name and black_name.lower() == user:
        color, my_rating, opp_rating = "black", black.get("rating"), white.get("rating")

    time_control = game_json.get("time_control")
    return GameRow(
        id=game_json["uuid"],
        url=game_json.get("url"),
        time_class=game_json.get("time_class"),
        time_control=time_control,
        white=white_name,
        black=black_name,
        result=headers.get("Result"),
        end_time=end_time,
        pgn=pgn_text or None,
        color=color,
        my_rating=my_rating,
        opp_rating=opp_rating,
        opening_eco=headers.get("ECO"),
        played_at=_played_at(headers, end_time),
        moves=_moves(game, time_control) if game is not None else [],
    )
