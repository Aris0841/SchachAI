import json
import random
import subprocess
import sys
from time import perf_counter

import chess
import pytest

from chess_app import create_app
from chess_app.engines import EngineConfig, PlayerImitationEngine
from chess_app.training.corpus import ROOT, decisions, parse_one, read, save, split, validate_files
from chess_app.training.features import INDEX, candidates
from chess_app.training.policy import distribution
from chess_app.training.quality import analyze, classify
from chess_app.training.style import book, key
from chess_app.training.train_player import activate, add_source, publish

HEADER = """[Event "Live"]
[Site "Local"]
[Date "2025.05.01"]
[Round "-"]
[White "Alice"]
[Black "FluorescentParallel"]
[Result "0-1"]
[WhiteElo "400"]
[BlackElo "305"]
[TimeControl "600"]
"""
PGN = HEADER + "\n1. e4 e5 2. Nf3 Nc6 0-1\n"


def test_validation_and_ownership(tmp_path):
    source = tmp_path / "source.pgn"
    source.write_text(PGN + PGN + PGN.replace("Nc6", "Na9"), encoding="utf8")
    add_source(source, tmp_path)
    add_source(source, tmp_path)
    games = validate_files(tmp_path)
    assert len(games) == 1
    assert len(read(tmp_path / "reports/validation.json")["excluded"]) == 2
    assert [move.uci() for _, move in decisions(games[0])] == ["e7e5", "b8c6"]
    assert games[0]["outcome"] == "W" and games[0]["elo"] == 305


@pytest.mark.parametrize("old,new", [
    ("FluorescentParallel", "Other"), ("0-1","*"), ("600","?"), ("305","-1"),
    ("2025.05.01", "2025.15.01"), ("1. e4", '[Variant "Atomic"]\n1. e4'),
    ("e5", "e4"), ("Alice","FluorescentParallel"),
])
def test_bad_training_game(old, new):
    with pytest.raises(ValueError):
        parse_one(PGN.replace(old,new))


def test_custom_start():
    game = parse_one(HEADER + '[FEN "7k/8/8/8/8/8/p7/7K b - - 0 42"]\n[SetUp "1"]\n42... a1=Q+ 0-1')
    b, move = next(decisions(game))
    assert b.fullmove_number == 42 and move.uci() == "a2a1q"


def test_candidates_are_live_only():
    b = chess.Board()
    moves, rows = candidates(b)
    assert len(moves) == len(rows) == 20
    assert rows[moves.index("e2e4")][INDEX["center"]]
    assert not b.move_stack
    b.push_san("e4")
    moves, rows = candidates(b)
    assert all(not row[INDEX["white"]] for row in rows)
    assert rows[moves.index("b8c6")][INDEX["develop"]]
    assert all(b.is_legal(chess.Move.from_uci(m)) for m in moves)


def test_published_split_has_no_overlap():
    evaluation = read(ROOT / "reports/evaluation.json")
    groups = evaluation["ids"]
    assert [len(group) for group in groups] == evaluation["split"]
    assert len(set().union(*groups)) == sum(evaluation["split"])


@pytest.mark.skipif(not (ROOT / "processed/games.json").exists(),
                    reason="Der private Partiekorpus ist im Git-Checkout nicht enthalten.")
def test_training_corpus_and_book():
    games = read(ROOT / "processed/games.json")
    parts = split(games)
    assert max(g["date"]+g["time"] for g in parts[0]) <= parts[1][0]["date"]+parts[1][0]["time"]
    evaluation = read(ROOT / "reports/evaluation.json")
    assert [sorted(g["id"] for g in part) for part in parts] == evaluation["ids"]
    assert len({g["id"] for g in games}) == len(games)
    assert book(parts[0]) == read(ROOT / "processed/book.json")


def test_opening_probabilities():
    sample = book([parse_one(PGN)])
    b = chess.Board()
    assert key(b) not in sample
    b.push_san("e4")
    assert sample[key(b)]["moves"] == {"e7e5":1}
    model = dict(method="book", book=sample, trees=[], temp=1., error_weight=0.)
    moves, rows = candidates(b)
    p = distribution(model, key(b), moves, rows)
    assert sum(p) == pytest.approx(1)
    assert 1/20 < p[moves.index("e7e5")] < 1 and min(p) > 0


def test_training_roundtrip(tmp_path):
    pytest.importorskip("sklearn")
    from chess_app.training.features import extract
    from chess_app.training.learn import train
    games = [parse_one(PGN.replace("1. e4", "1. "+m)) for m in ("e4","d4","b3","g3","c3")]
    parts = split(games)
    groups = extract(games, tmp_path)
    assert all(g["moves"][g["y"]] in ("e7e5", "b8c6") for g in groups)
    model, evaluation = train(groups, parts, book(parts[0]), estimators=3)
    assert evaluation["decisions"] == [6,2,2]
    save(tmp_path / "reports/validation.json", {})
    for version in (1,2):
        assert publish(tmp_path,{}, {}, model,evaluation) == version
    activate(tmp_path,1)
    assert read(tmp_path / "profile.json")["version"] == 1
    loaded = read(tmp_path / "models/v1/model.json")
    b = chess.Board()
    assert PlayerImitationEngine(loaded).choose_move(b, EngineConfig()) in b.legal_moves


def test_offline_cli_fresh_interpreter(tmp_path):
    pytest.importorskip("sklearn")
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw/games.pgn").write_text(
        "".join(PGN.replace("1. e4","1. "+m) for m in ("e4","d4","b3","g3","c3")), encoding="utf8")
    code = ("import sys; from chess_app.training import train_player as cli; "
            "cli.ROOT = cli.Path(sys.argv.pop(1)); cli.main()")
    subprocess.run([sys.executable, "-c", code, str(tmp_path), "--player", "momo", "--no-stockfish"],
                   check=True, timeout=60)
    assert (tmp_path / "reports/analyse.md").is_file()
    assert read(tmp_path / "profile.json")["split"] == [3,1,1]


def test_measured_selection():
    report = read(ROOT / "reports/evaluation.json")
    chosen = report["method"]
    losses = report["validation"]
    assert losses[chosen]["all"]["loss"] <= losses["style"]["all"]["loss"]
    assert report["test"][chosen]["all"]["n"] == report["decisions"][-1]


def test_official_install_and_cache(tmp_path):
    from chess_app.training.quality import find_engine
    import sqlite3
    if not find_engine():
        pytest.skip("Optionale lokale Stockfish-Installation fehlt")
    (tmp_path / "processed").mkdir()
    sample = [parse_one(PGN)]
    first = analyze(sample, tmp_path, nodes=100)
    assert first["all"]["n"] == 2
    assert analyze(sample, tmp_path, nodes=100) == first
    with sqlite3.connect(tmp_path/"processed/cache.sqlite") as db:
        assert db.execute("SELECT COUNT(*) FROM scores").fetchone()[0] == 4


def test_live_momo(app):
    engine = app.extensions["momo"].engine(app.extensions["momo"].active())
    b, rng = chess.Board(), random.Random(12)
    config = EngineConfig(seed=23)
    assert len({engine.choose_move(b, EngineConfig(seed=i)) for i in range(10)}) > 1
    for _ in range(10):
        for _ in range(4):
            b.push(rng.choice(list(b.legal_moves)))
        snapshot = b.fen()
        move = engine.choose_move(b,config)
        assert move in b.legal_moves and move == engine.choose_move(b,config)
        assert b.fen() == snapshot
    start = perf_counter()
    move, details = engine.decide(b, EngineConfig(seconds=0))
    assert details["fallback"] and move in b.legal_moves and perf_counter()-start < .2


def test_missing_model(tmp_path):
    client = create_app(dict(TESTING=True, DATABASE=tmp_path/"test.sqlite", MOMO_ROOT=tmp_path)).test_client()
    assert not client.get("/api/momo").json["available"]
    assert client.post("/api/games", json=dict(color="white",level="momo")).status_code == 503
    assert client.post("/api/games", json=dict(color="white",level="normal")).status_code == 201


def test_quality(tmp_path):
    assert not analyze([],tmp_path,path="no-such-stockfish-1234")["available"]
    assert classify(dict(cp=200,mate=None),dict(cp=-2,mate=None)) == ("blunder",202)
    assert classify(dict(cp=None,mate=3),dict(cp=40,mate=None)) == ("mate_missed",None)
    assert classify(dict(cp=None,mate=1),dict(cp=None,mate=0)) == ("mate_kept",None)


@pytest.mark.parametrize("side",["black","white"])
def test_momo_game(client,side):
    profile = client.get("/api/momo").json
    assert profile["available"] and "FluorescentParallel" not in json.dumps(profile)
    assert profile["dialogues"]["start"] and client.get("/static/avatars/momo.png").status_code == 200
    game = client.post("/api/games",json=dict(color=side,level="momo")).json
    url = "/api/games/"+game["id"]
    assert game["modelVersion"] == profile["version"]
    if side == "white":
        game = client.post(url+"/move",json=dict(uci="e2e4",version=0)).json
    result = client.post(url+"/ai",json=dict(version=game["version"])).json
    assert result["turn"] == side and not result["fallback"]
    assert "Momo" in client.get(url+"/pgn").text
    assert client.get("/api/current").json["level"] == "momo"
