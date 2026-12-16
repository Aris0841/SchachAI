import io
import json

import chess
import chess.pgn
import pytest

from chess_app import Problem
from chess_app.database import db
from chess_app.game_service import legal, play

FEN = "r3k2r/8/8/8/8/8/8/R3K2R"


@pytest.mark.parametrize("color,turn,rank", [("white","w","1"), ("black","b","8")])
@pytest.mark.parametrize("dest,src,target,san", [("g","h","f","O-O"),("c","a","d","O-O-O")])
def test_castle_end_to_end(app, client, color, turn, rank, dest, src, target, san):
    app.config["CLOCK_MS"] = lambda: 10_000
    state = client.post("/api/games",json=dict(color=color,level="momo",
                        timeControl=dict(seconds=180,increment=2))).json
    url = "/api/games/"+state["id"]
    start = FEN+" "+turn+" KQkq - 0 1"
    with app.app_context(), db() as conn:
        timer = {**state["clock"], "running":color}
        conn.execute("UPDATE games SET initial=?, clock=?", (start,json.dumps(timer)))
    uci, rook = "e"+rank+dest+rank, src+rank+target+rank
    assert dict(uci=uci,rook=rook,capture=False) in client.get(url+"/legal").json["legal"]
    moved = client.post(url+"/move",json=dict(version=0,uci=uci)).json
    assert len(moved["history"]) == 1 and moved["history"][0]["san"] == san
    assert moved["history"][0]["rook"] == rook
    assert moved["pieces"][dest+rank].lower() == "k"
    assert moved["pieces"][target+rank].lower() == "r"
    assert src+rank not in moved["pieces"] and "e"+rank not in moved["pieces"]
    assert moved["clock"][color] == 182000
    assert moved["captures"][color] == []
    exported = client.get(url+"/pgn").text
    assert san in exported
    pgn = chess.pgn.read_game(io.StringIO(exported))
    assert pgn.end().board().fen() == moved["fen"]
    assert client.get(url).json["history"] == moved["history"]
    undo = client.post(url+"/undo",json=dict(version=1)).json
    assert undo["fen"] == start and undo["clock"][color] == 180000


@pytest.mark.parametrize("fen,sequence", [
    (FEN+" w KQkq - 0 1","e1e2 e8e7 e2e1 e7e8"),
    (FEN+" w KQkq - 0 1","h1h2 h8h7 h2h1 h7h8"),
    ("4k3/8/8/8/8/8/8/4KB1R w K - 0 1",""),
    ("k3r3/8/8/8/8/8/8/4K2R w K - 0 1",""),
    ("k4r2/8/8/8/8/8/8/4K2R w K - 0 1",""),
    ("k5r1/8/8/8/8/8/8/4K2R w K - 0 1",""),
])
def test_no_castle(fen,sequence):
    board = chess.Board(fen)
    for uci in sequence.split():
        play(board,uci)
    assert "e1g1" not in {m["uci"] for m in legal(board)}
    with pytest.raises(Problem):
        play(board,"e1g1")
