"""Optional local integration run with Nova playing the human side via HTTP API."""
from pathlib import Path
from tempfile import TemporaryDirectory

import chess

from chess_app import create_app
from chess_app.engines import EngineConfig, MinimaxEngine


def match(app, strength, seconds, bonus):
    client = app.test_client()
    data = dict(level="momo", momoDifficulty=strength, color="white" if strength % 2 else "black")
    if seconds:
        data["timeControl"] = dict(seconds=seconds, increment=bonus)
    g = client.post("/api/games", json=data).json
    path = "/api/games/" + g["id"]
    b = chess.Board()
    fallback = 0
    while not g["result"]:
        assert b.fen() == g["fen"]
        assert g["momoDifficulty"] == strength
        human = g["turn"] == g["color"]
        payload = dict(version=g["version"])
        if human:
            payload["uci"] = MinimaxEngine().choose_move(b, EngineConfig(seconds=.015)).uci()
        reply = client.post(path + ("/move" if human else "/ai"), json=payload)
        assert reply.status_code == 200, reply.json
        g = reply.json
        if g["ply"] > len(b.move_stack):
            b.push_uci(g["history"][-1]["uci"])
        fallback += int(g.get("fallback",False))
        assert g["fen"] == b.fen()
        assert g["ply"] < 600
    if not g["reason"].startswith("Zeitüberschreitung"):
        assert b.result() == g["result"]
    assert client.get(path).json["result"] == g["result"]
    print(f"Stufe {strength}, {seconds}+{bonus}, Mensch {g['color']}, {g['ply']} Halbzüge, "
          f"{g['result']} {g['reason']}, Ersatz {fallback}", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        app = create_app(dict(DATABASE=Path(temp)/"matches.db",TESTING=True,MOMO_SEED=37))
        for strength, (seconds, bonus) in enumerate([(0,0),(60,0),(120,1),(180,2),(300,3)],1):
            match(app,strength,seconds,bonus)
