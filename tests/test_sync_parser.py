import json
from pathlib import Path

import pytest

from chess_tutor.sync.parser import parse_game

FIXTURE = Path(__file__).parent / "fixtures" / "chesscom" / "month.json"


@pytest.fixture
def games():
    return json.loads(FIXTURE.read_text())["games"]


def by_rules(games, time_class):
    return next(g for g in games if g["time_class"] == time_class)


def test_chess960_is_skipped(games):
    assert parse_game(by_rules(games, "blitz"), "alice") is None


def test_black_user_with_mixed_case_name(games):
    row = parse_game(by_rules(games, "rapid"), "alice")
    assert row.id == "aaaaaaaa-0000-0000-0000-000000000001"
    assert (row.white, row.black) == ("Bob", "Alice")
    assert row.color == "black"
    assert row.my_rating == 1450
    assert row.opp_rating == 1500
    assert row.result == "0-1"
    assert row.time_control == "600+5"


def test_unmatched_user_gets_null_color_and_ratings(games):
    row = parse_game(by_rules(games, "rapid"), "someone-else")
    assert row is not None
    assert (row.color, row.my_rating, row.opp_rating) == (None, None, None)


def test_played_at_and_eco(games):
    row = parse_game(by_rules(games, "rapid"), "ALICE")
    assert row.played_at == "2026-11-03T18:04:12Z"
    assert row.opening_eco == "C50"


def test_played_at_falls_back_to_end_time(games):
    game = by_rules(games, "rapid")
    game["pgn"] = game["pgn"].replace('[UTCDate "2026.11.03"]\n', "")
    row = parse_game(game, "alice")
    assert row.played_at == "2026-11-03T18:06:40Z"  # end_time 1793729200


def test_rapid_moves_clock_and_time_spent(games):
    row = parse_game(by_rules(games, "rapid"), "alice")
    assert len(row.moves) == 8
    assert [m.ply for m in row.moves] == list(range(1, 9))
    first, second = row.moves[0], row.moves[2]
    assert first.san == "e4"
    assert first.fen_before.startswith("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w")
    assert (first.clock_ms, first.time_spent_ms) == (600_000, 5_000)
    assert (second.clock_ms, second.time_spent_ms) == (587_000, 18_000)
    # black's first move: base 600 s, clock 603 s -> 600-603+5 = 2 s
    assert row.moves[1].time_spent_ms == 2_000
    # fractional clock rounded to ms
    assert row.moves[4].clock_ms == 580_500


def test_time_spent_clamped_at_zero(games):
    game = by_rules(games, "rapid")
    game["pgn"] = game["pgn"].replace("4. Qf3 {[%clk 0:09:44]}", "4. Qf3 {[%clk 0:09:50]}")
    row = parse_game(game, "alice")
    assert row.moves[6].time_spent_ms == 0


def test_daily_game_has_null_clocks(games):
    row = parse_game(by_rules(games, "daily"), "alice")
    assert row.color == "white"
    assert len(row.moves) == 4
    assert all(m.clock_ms is None and m.time_spent_ms is None for m in row.moves)


def test_daily_game_clock_comments_are_ignored(games):
    daily = dict(by_rules(games, "daily"))
    headers = daily["pgn"].split("\n\n", 1)[0]
    daily["pgn"] = (
        headers + "\n\n1. e4 {[%clk 0:00:45.9]} 1... d5 {[%clk 0:00:08.5]} "
        "2. exd5 {[%clk 0:06:25.7]} 2... Qxd5 {[%clk 0:00:01.8]} 1/2-1/2\n"
    )
    row = parse_game(daily, "alice")
    assert len(row.moves) == 4
    assert all(m.clock_ms is None and m.time_spent_ms is None for m in row.moves)
