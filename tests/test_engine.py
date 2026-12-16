import random
from time import perf_counter

import chess
import pytest

from chess_app.engines import EngineConfig, MinimaxEngine, PlayerImitationEngine


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_random_positions(level):
    rng = random.Random(64)
    board = chess.Board()
    engine = MinimaxEngine()
    for _ in range(10):
        for _ in range(3):
            board.push(rng.choice(list(board.legal_moves)))
        snapshot = board.fen(), board.move_stack.copy()
        assert engine.choose_move(board, EngineConfig(level, .025)) in board.legal_moves
        assert snapshot == (board.fen(), board.move_stack)


@pytest.mark.parametrize("limit", [0, .04])
def test_timeout(limit):
    board = chess.Board()
    start = perf_counter()
    move = MinimaxEngine().choose_move(board, EngineConfig("hard", limit))
    assert perf_counter() - start < limit + .25
    assert move in board.legal_moves
    assert not board.move_stack


def test_mate_in_one():
    board = chess.Board()
    for uci in "f2f3 e7e5 g2g4".split():
        board.push_uci(uci)
    assert MinimaxEngine().choose_move(board, EngineConfig()).uci() == "d8h4"


def test_no_fake_imitation():
    with pytest.raises(NotImplementedError):
        PlayerImitationEngine().choose_move(chess.Board(), EngineConfig())
