from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import chess
import pytest

from chess_app import create_app
from chess_app.database import db


def test_restore_and_undo(client, game, app):
    assert len(client.get(game + "/legal").json["legal"]) == 20
    first = client.post(game + "/move", json=dict(version=0, uci="e2e4")).json
    assert first["history"][0]["san"] == "e4"
    assert first["turn"] == "black" and not first["legal"]
    second = client.post(game + "/ai", json=dict(version=1)).json
    assert second["version"] == 2 and second["turn"] == "white"
    restarted = create_app(dict(DATABASE=app.config["DATABASE"])).test_client()
    restarted.set_cookie("rochade", client.get_cookie("rochade").value)
    assert restarted.get("/api/current").json == second
    assert client.get(game + "?ply=1").json["fen"] == first["fen"]
    undo = client.post(game + "/undo", json=dict(version=2)).json
    assert undo["fen"] == chess.STARTING_FEN and undo["version"] == 3
    assert client.post(game + "/undo", json=dict(version=3)).status_code == 422


def test_black(client):
    game = client.post("/api/games", json=dict(level="easy", color="black")).json
    url = "/api/games/" + game["id"]
    assert client.post(url + "/move", json=dict(version=0, uci="e2e4")).status_code == 409
    ai = client.post(url + "/ai", json=dict(version=0)).json
    assert ai["turn"] == "black" and not ai["canUndo"]
    assert client.post(url + "/undo", json=dict(version=1)).status_code == 422
    client.post(url + "/move", json=dict(version=1, uci="e7e5"))
    assert client.post(url + "/undo", json=dict(version=2)).json["fen"] == ai["fen"]


def test_archive(client, game):
    result = client.post(game + "/resign", json=dict(version=0)).json
    assert result["result"] == "0-1" and result["reason"] == "Aufgabe"
    for action in ["move", "ai", "claim", "undo", "resign"]:
        assert client.post(game + "/" + action, json=dict(version=1)).status_code == 409
    assert not client.get(game + "/legal").json["legal"]
    assert client.get("/api/games").json[0]["id"] == result["id"]
    data = dict(id=result["id"], version=1, color="random", level="hard")
    assert client.post("/api/games", json=data).status_code == 201
    assert client.post("/api/games", json=data).status_code == 409
    assert client.get(game).json["result"] == "0-1"


def test_claim(client, app, game):
    assert client.post(game + "/claim", json=dict(version=0)).status_code == 422
    with app.app_context(), db() as conn:
        conn.execute("UPDATE games SET moves=?", ("g1f3 g8f6 f3g1 f6g8 " * 2,))
    assert client.get(game).json["canClaim"]
    assert client.post(game + "/claim", json=dict(version=0)).json["result"] == "1/2-1/2"


def test_separate_games(app, client, game):
    other = app.test_client()
    other.post("/api/games", json=dict(color="white", level="normal"))
    assert other.get(game).status_code == 404
    assert other.get(game + "/pgn").status_code == 404
    assert other.post(game + "/resign", json=dict(version=0)).status_code == 404
    client.post(game + "/move", json=dict(version=0, uci="e2e4"))
    assert not other.get("/api/current").json["history"]


def test_duplicate_parallel_ai(app, client, game):
    barrier = Barrier(2)

    class RacingEngine:
        def choose_move(self, board, config):
            barrier.wait(timeout=5)
            return board.parse_san("e5")

    app.config["ENGINE"] = RacingEngine()
    data = dict(version=0, uci="e2e4")
    assert client.post(game + "/move", json=data).status_code == 200
    assert client.post(game + "/move", json=data).status_code == 409
    cookie = client.get_cookie("rochade").value

    def request_ai(_):
        tab = app.test_client()
        tab.set_cookie("rochade", cookie)
        return tab.post(game + "/ai", json=dict(version=1)).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(request_ai, range(2))) == [200, 409]
    assert len(client.get(game).json["history"]) == 2
    assert client.post(game + "/ai", json=dict(version=2)).status_code == 409


@pytest.mark.parametrize("data,status", [
    ([], 400), ({"version": True}, 400), ({"version": -1}, 409),
    ({"version": 0, "uci": []}, 400), ({"version": 0, "uci": "e2e5"}, 422),
])
def test_bad_requests(client, game, data, status):
    response = client.post(game + "/move", json=data)
    assert response.status_code == status and response.json["error"]
    assert client.get(game).json["version"] == 0


def test_errors_and_resources(client):
    assert client.get("/").status_code == 200
    for resource in ["css/style.css", "js/board.js", "js/app.js", "js/profiles.js",
                     "js/ui.js", "sky.svg", "nova.svg", "you.svg"] + [
                     f"pieces/{side}{kind}.svg" for side in "wb" for kind in "kqrbnp"]:
        assert client.get("/static/" + resource).status_code == 200
    assert client.post("/api/games", json=dict(color="white", level=[])).status_code == 400
    assert client.post("/api/games", data="bad").status_code == 415
    assert client.get("/api/unknown").json["error"]
    assert client.post("/api/current").status_code == 405
