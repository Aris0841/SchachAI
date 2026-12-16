import math
import random
from time import perf_counter

import chess
import pytest

from chess_app.engines import EngineConfig
from chess_app.engines.momo_strength import adjust
from chess_app.training.features import candidates, INDEX
from chess_app.training.policy import distribution
from chess_app.training.style import key


@pytest.fixture
def momo(app):
    registry = app.extensions["momo"]
    return registry.engine(registry.active())


@pytest.mark.parametrize("strength", range(1,6))
def test_legal_and_deadline(momo,strength):
    board = chess.Board()
    for san in ("e4","e5","Nf3","Nc6","Bc4","Bc5"):
        board.push_san(san)
    fen = board.fen()
    move, details = momo.decide(board,EngineConfig(difficulty=strength,seed=5))
    assert move in board.legal_moves and not details["fallback"]
    assert board.fen() == fen
    start = perf_counter()
    quick, details = momo.decide(board,EngineConfig(difficulty=strength,seconds=0))
    assert quick in board.legal_moves and details["fallback"]
    assert perf_counter() - start < .15


def test_original_distribution_seed_and_personal_style(momo):
    board = chess.Board()
    moves, rows = candidates(board)
    raw = distribution(momo.model,key(board),moves,rows)
    assert adjust(board,moves,rows,raw,2,0) == raw
    for seed in range(4):
        expected = random.Random(seed).choices(moves,raw)[0]
        assert momo.choose_move(board,EngineConfig(difficulty=2,seed=seed)).uci() == expected
    relaxed = adjust(board,moves,rows,raw,1,0)
    entropy = lambda weights: -sum(w*math.log(w) for w in weights)
    assert entropy(relaxed) > entropy(raw)
    assert raw.index(max(raw)) == relaxed.index(max(relaxed))
    for level in range(1,6):
        base = adjust(board,moves,rows,raw,level,perf_counter()+2)
        shifted = adjust(board,moves,rows,raw[::-1],level,perf_counter()+2)
        assert base != pytest.approx(shifted)
        assert min(base)>0 and sum(base) == pytest.approx(1)


def test_tactical_improvement_and_castle_features(momo):
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    moves, rows = candidates(board)
    assert {m for m,r in zip(moves,rows) if r[INDEX["castle"]]} == {"e1g1","e1c1"}
    raw = distribution(momo.model,key(board),moves,rows)
    outcomes = []
    for level in range(1,6):
        probs = adjust(board,moves,rows,raw,level,perf_counter()+2)
        outcomes.append(sum(p for p,r in zip(probs,rows) if r[INDEX["victim"]] == 500))
    assert outcomes[0] < outcomes[1] < outcomes[2]
    assert min(outcomes[3:]) > outcomes[1] and outcomes[4] > .95


@pytest.mark.parametrize("value", [True,0,6,"2",1.5])
def test_bad_strength(client,value):
    response=client.post("/api/games",json=dict(color="white",level="momo",momoDifficulty=value))
    assert response.status_code == 400


def test_timeout_in_deeper_search(momo, monkeypatch):
    def interrupted(*args):
        raise TimeoutError
    monkeypatch.setattr("chess_app.engines.momo_strength.search_scores",interrupted)
    board = chess.Board()
    assert momo.choose_move(board,EngineConfig(difficulty=5)) in board.legal_moves
