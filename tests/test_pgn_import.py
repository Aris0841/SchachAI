import io

import chess.pgn
import pytest

from chess_app.database import db

FIRST = """[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1.e4 {Kommentar} e5 (1... c5) 2. Nf3 Nc6 1-0
"""
SECOND = """[White "Bob"]
[Black "Alice"]
[SetUp "1"]
[FEN "7k/8/8/8/8/8/p7/7K b - - 0 42"]

42... a1=Q+ 0-1
"""


@pytest.fixture
def profile(client):
    response = client.post("/api/profiles", json={"name": "Alice"})
    return "/api/profiles/" + response.json["id"]


def upload(client, profile, text):
    return client.post(profile + "/import", data={"file": (io.BytesIO(text.encode()), "games.pgn")})


def test_multiple_games(app, client, profile):
    text = FIRST + "\n" + SECOND
    assert upload(client, profile, text).json == dict(imported=2, duplicates=0, examples=3)
    assert upload(client, profile, text).json["duplicates"] == 2
    assert len(client.get("/api/games").json) == 2
    with app.app_context():
        row = db().execute("SELECT * FROM examples WHERE color='black'").fetchone()
        assert row["move_number"] == 42 and row["uci"] == "a2a1q"
        assert row["result"] == "0-1" and row["fen"].endswith("0 42")
        assert profile.endswith(row["player_id"])
    path = "/api/games/" + row["game_id"]
    assert client.get(path).json["history"][0]["san"] == "a1=Q+"
    pgn = client.get(path + "/pgn").text
    parsed = chess.pgn.read_game(io.StringIO(pgn))
    assert parsed.board().fen() == row["fen"] and not parsed.errors
    assert upload(client, profile, pgn).json["duplicates"] == 1
    assert client.patch(profile, json=dict(name="New")).json["name"] == "New"
    assert client.delete(profile).status_code == 200
    assert not client.get("/api/games").json
    with app.app_context():
        assert not db().execute("SELECT * FROM examples").fetchall()


def test_export(client, game):
    client.post(game + "/move", json=dict(version=0, uci="e2e4"))
    client.post(game + "/resign", json=dict(version=1))
    response = client.get(game + "/pgn")
    assert "attachment" in response.headers["Content-Disposition"]
    parsed = chess.pgn.read_game(io.StringIO(response.text))
    assert parsed.headers["Result"] == "0-1"
    assert [m.uci() for m in parsed.mainline_moves()] == ["e2e4"]


@pytest.mark.parametrize("bad", [
    "Müll", FIRST.replace("Nf3", "Nf9"), FIRST.replace("Nc6", "Mist Nc6"),
    FIRST.replace("c5", "c4"), FIRST.replace("1-0", "0-1", 1),
    FIRST.replace("Alice", "Mallory"), FIRST.replace("e4", "--"),
    FIRST.replace("e4", "e4+"), FIRST.replace("1-0\n", ""),
    SECOND.replace("7k", "8"), SECOND.replace("0 42", "0 1"),
    SECOND.replace('SetUp "1"', 'SetUp "0"'), FIRST + "ungültiger Rest",
])
def test_no_partial_import(client, profile, bad):
    response = upload(client, profile, FIRST + "\n" + bad)
    assert response.status_code == 422 and response.json["error"]
    assert client.get("/api/games").json == []


def test_limits_and_isolation(client, app, profile):
    assert upload(client, profile, "").status_code == 422
    assert upload(client, profile, "x" * 2**21).status_code == 413
    assert upload(app.test_client(), profile, FIRST).status_code == 404
    assert client.post("/api/profiles", json={"name": "alice"}).status_code == 409
