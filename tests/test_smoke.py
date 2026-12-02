import importlib
from pathlib import Path

import chess.pgn
import pytest

SAMPLE = Path(__file__).parent / "fixtures" / "pgn" / "sample.pgn"


def test_sample_pgn_parses():
    with SAMPLE.open() as handle:
        game = chess.pgn.read_game(handle)
    assert game is not None
    assert game.headers["Result"] == "1-0"
    assert game.end().board().is_checkmate()


@pytest.mark.parametrize("name", ["sync", "analysis", "classify", "insights", "training", "api"])
def test_subpackages_import(name):
    importlib.import_module(f"chess_tutor.{name}")
