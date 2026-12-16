import chess
import pytest

from chess_app import Problem
from chess_app.game_service import legal, outcome, play, restore


def position(moves):
    board = chess.Board()
    for move in moves.split():
        play(board, move)
    return board


def test_opening():
    board = chess.Board()
    assert len(legal(board)) == 20
    play(board, "e2e4")
    assert board.piece_at(chess.E4) == chess.Piece(chess.PAWN, chess.WHITE)
    before = board.fen()
    for bad in ["e4e5", "a7a4", "0000", "b8z9", "e7e5q", None]:
        with pytest.raises(Problem):
            play(board, bad)
        assert board.fen() == before


def test_check_and_mate():
    assert position("e2e4 d7d5 f1b5").is_check()
    board = position("f2f3 e7e5 g2g4 d8h4")
    assert outcome(board) == ("0-1", "Schachmatt")
    assert not legal(board)
    board.halfmove_clock = 150
    assert outcome(board)[1] == "Schachmatt"


@pytest.mark.parametrize("fen,reason", [
    ("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", "Patt"),
    ("7k/8/6K1/8/8/8/8/B7 b - - 0 1", "Unzureichendes Mattmaterial"),
])
def test_draws(fen, reason):
    assert outcome(chess.Board(fen)) == ("1/2-1/2", reason)


@pytest.mark.parametrize("target,rook", [("g1", "f1"), ("c1", "d1")])
def test_castle(target, rook):
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    play(board, "e1" + target)
    assert board.piece_type_at(chess.parse_square(rook)) == chess.ROOK


@pytest.mark.parametrize("fen,move", [
    ("k4r2/8/8/8/8/8/8/4K2R w K - 0 1", "e1g1"),
    ("k3r3/8/8/8/8/8/4N3/4K3 w - - 0 1", "e2f4"),
])
def test_exposing_king(fen, move):
    with pytest.raises(Problem):
        play(chess.Board(fen), move)


def test_en_passant():
    board = position("e2e4 a7a6 e4e5 d7d5")
    assert {"uci": "e5d6", "capture": True} in legal(board)
    play(board, "e5d6")
    assert board.piece_at(chess.D5) is None


@pytest.mark.parametrize("symbol", "qrbn")
def test_promotion(symbol):
    board = chess.Board("7k/P7/8/8/8/8/8/K7 w - - 0 1")
    with pytest.raises(Problem):
        play(board, "a7a8")
    play(board, "a7a8" + symbol)
    assert board.piece_at(chess.A8).symbol() == symbol.upper()


def test_repetition():
    cycle = "g1f3 g8f6 f3g1 f6g8 "
    board = restore(dict(initial=chess.STARTING_FEN, moves=cycle * 2))
    assert outcome(board)[0] is None
    assert outcome(board, True)[1] == "Dreifache Stellungswiederholung"
    assert outcome(position(cycle * 4))[1] == "Fünffache Stellungswiederholung"


def test_move_rules():
    board = chess.Board("7k/8/8/8/8/8/8/KR6 w - - 100 51")
    assert outcome(board)[0] is None
    assert outcome(board, True)[1] == "50-Züge-Regel"
    board.halfmove_clock = 150
    assert outcome(board)[1] == "75-Züge-Regel"
