import chess
import pytest

from chess_app import create_app
from chess_app.clock import budget, flag_result
from chess_app.database import db


@pytest.fixture
def now(app):
    ticks = [1_000_000]
    app.config["CLOCK_MS"] = lambda: ticks[0]
    return ticks


def create(client, seconds=60, bonus=2, **params):
    response = client.post("/api/games", json={
        "timeControl": {"seconds": seconds, "increment": bonus},
        "level": "easy", "color": "white", **params})
    assert response.status_code == 201
    return response.json


def change(client, g, action, **data):
    return client.post("/api/games/"+g["id"]+"/"+action, json={"version":g["version"], **data})


def test_unlimited(client, game, now):
    now[0] += 10**10
    assert client.get("/api/current").json["clock"] is None
    assert client.get(game).json["live"]


@pytest.mark.parametrize("seconds,bonus", [(60,0),(120,1),(180,0),(180,2),(300,0),(300,3),
                                           (600,0),(900,10),(1200,0),(1800,0),(452,13)])
def test_formats(client, now, seconds, bonus):
    g = create(client, seconds, bonus)
    assert g["clock"]["running"] == "white" and g["clock"]["increment"] == bonus
    now[0] += 451
    move = change(client,g,"move",uci="e2e4").json
    assert move["clock"]["white"] == (seconds+bonus)*1000-451
    assert move["clock"]["black"] == seconds*1000
    assert move["clock"]["running"] == "black"
    assert f'[TimeControl "{seconds}+{bonus}"]' in change_export(client,g)


def change_export(client,g):
    return client.get("/api/games/"+g["id"]+"/pgn").text


@pytest.mark.parametrize("tc", [[],{},True,{"seconds":0},{"seconds":86401},
                                {"seconds":True},{"seconds":2,"increment":-1},
                                {"seconds":30,"increment":.5}])
def test_bad_clock(client, tc):
    assert client.post("/api/games", json=dict(color="white",level="normal",timeControl=tc)).status_code == 400
    assert not client.get("/api/current").json["id"]


def test_reload_illegal_and_undo(client, app, now):
    g = create(client)
    now[0] += 3000
    assert change(client,g,"move",uci="e2e5").status_code == 422
    for _ in range(5):
        snapshot = client.get("/api/clock").json
        assert snapshot["clock"]["white"] == 57000 and snapshot["version"] == 0
    new = create_app(dict(DATABASE=app.config["DATABASE"], CLOCK_MS=lambda:now[0])).test_client()
    new.set_cookie("rochade", client.get_cookie("rochade").value)
    now[0] += 1000
    g = new.get("/api/current").json
    assert g["clock"]["white"] == 56000 and g["clock"]["running"] == "white"
    first = change(client,g,"move",uci="e2e4").json
    assert change(new,g,"move",uci="d2d4").status_code == 409
    now[0] += 2000
    second = change(client,first,"ai").json
    assert second["clock"]["black"] == 60000 and second["clock"]["white"] == 58000
    now[0] += 500
    undo = change(client,second,"undo").json
    assert undo["clock"]["white"] == 55500 and undo["clock"]["black"] == 58000
    assert undo["clock"]["running"] == "white" and undo["history"] == []


def test_timeout_stops_and_restart(client, now):
    g = create(client)
    now[0] += 60000
    late = change(client,g,"move",uci="e2e4").json
    assert late["result"] == "0-1" and late["history"] == []
    assert late["clock"]["running"] is None and late["clock"]["white"] == 0
    assert late["reason"] == "Zeitüberschreitung"
    assert change(client,late,"undo").status_code == 409
    assert '[Termination "time forfeit"]' in change_export(client,g)
    now[0] += 100000
    assert client.get("/api/current").json == late
    fresh = create(client,120,1,id=g["id"],version=late["version"])
    assert fresh["clock"]["white"] == 120000 and fresh["id"] != g["id"]
    assert client.get("/api/games").json[0]["id"] == g["id"]


def test_resign_freezes_clock(client, now):
    g = create(client)
    now[0] += 1200
    ended = change(client,g,"resign").json
    now[0] += 90000
    assert client.get("/api/current").json == ended
    assert ended["clock"]["white"] == 58800 and not ended["clock"]["running"]


def test_ai_loses_on_time(client, app, now, monkeypatch):
    g = create(client, 2, 1, color="black", level="momo", momoDifficulty=5)
    def slow(board, config):
        assert config.difficulty == 5 and 0 < config.seconds < .5
        now[0] += 2001
        return board.parse_san("e4"), {}
    monkeypatch.setattr(app.extensions["momo"].engine(g["modelVersion"]), "decide", slow)
    expired = change(client,g,"ai").json
    assert expired["result"] == "0-1" and not expired["history"]
    assert expired["clock"]["white"] == 0 and expired["clock"]["black"] == 2000


def test_timeout_without_material(client, app, now):
    create(client)
    with app.app_context(), db() as conn:
        conn.execute("UPDATE games SET initial='7k/8/8/8/8/8/8/KR6 w - - 0 1'")
    now[0] += 60100
    status = client.get("/api/clock").json
    assert status["version"] == 1 and not status["clock"]["running"]
    assert client.get("/api/current").json["result"] == "1/2-1/2"
    assert client.get("/api/clock").json == status


@pytest.mark.parametrize("fen,result", [
    ("7k/8/8/8/5n2/8/8/KQ6 w - - 0 1","1/2-1/2"),
    ("7k/8/8/8/5n2/8/8/KR6 w - - 0 1","0-1"),
    ("7k/8/8/8/8/8/8/KR6 b - - 0 1","1-0"),
    ("7k/8/8/8/8/8/8/KR6 b - - 149 80","1/2-1/2"),
    ("7k/8/8/8/8/8/1r6/KQ6 w - - 0 1","0-1"),
    ("7k/8/8/p1p1p1p1/P1P1P1P1/8/8/K7 w - - 0 1","1/2-1/2"),
])
def test_timeout_rules(fen,result):
    assert flag_result(chess.Board(fen))[0] == result


def test_budget():
    assert budget(1,None,2) == 1
    assert budget(1,None,5) > budget(1,None,1)
    assert budget(1,dict(running="white",white=400,increment=0),5) < .05
    assert budget(1,dict(running="black",black=15,increment=15),5) == 0
