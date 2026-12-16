import json
import secrets
from uuid import uuid4

import chess
import chess.pgn
from flask import Blueprint, Response, current_app, jsonify, render_template, request, session

from . import Problem, clock
from .database import db
from .engines import EngineConfig, MinimaxEngine
from .game_service import LEVELS, color, describe, legal, outcome, play, restore

api = Blueprint("game", __name__)
STALE = "Die Partie wurde bereits geändert. Der aktuelle Stand wird geladen."


def body():
    data = request.get_json()
    if not isinstance(data, dict):
        raise Problem("JSON-Objekt erwartet.")
    return data


def settle(game):
    """Persist a flag fall on first observation, even after a process restart."""
    if not game or game["result"] or not game["active"]:
        return game
    timer = clock.snapshot(game)
    if not clock.expired(timer):
        return game
    result, reason = clock.flag_result(restore(game))
    timer["running"] = None
    with db() as conn:
        conn.execute("""UPDATE games SET version=version+1, result=?, reason=?, clock=?
                        WHERE id=? AND version=? AND active=1 AND result IS NULL""",
                     (result, reason, json.dumps(timer), game["id"], game["version"]))
    return owned(game["id"], check_time=False)


def current():
    return settle(db().execute("SELECT * FROM games WHERE owner=? AND active=1",
                               (session["owner"],)).fetchone())


def owned(game_id, check_time=True):
    game = db().execute("SELECT * FROM games WHERE id=? AND owner=?",
                        (game_id, session["owner"])).fetchone()
    if not game:
        raise Problem("Partie nicht gefunden.", 404)
    return settle(game) if check_time else game


def check_version(game, data):
    if type(data.get("version")) is not int:
        raise Problem("Ganzzahlige Version erforderlich.")
    if not game["active"] or data["version"] != game["version"]:
        raise Problem(STALE, 409)


@api.get("/")
def index():
    return render_template("index.html")


@api.get("/api/current")
def get_current():
    game = current()
    if game:
        return describe(game)
    return describe(dict(id=None, version=0, initial=chess.STARTING_FEN, moves="", active=0,
                         color="white", level="normal", white="Du", black="Computer",
                         result=None, reason=None))


@api.get("/api/momo")
def momo():
    return current_app.extensions["momo"].info()


@api.get("/api/clock")
def clock_status():
    game = current()
    if not game:
        return dict(id=None)
    return dict(id=game["id"], version=game["version"], clock=clock.snapshot(game))


@api.post("/api/games")
def create_game():
    data = body()
    side, level = data.get("color"), data.get("level")
    if side not in ("white", "black", "random") or not isinstance(level, str) or level not in (*LEVELS, "momo"):
        raise Problem("Ungültige Farbe oder Spielstärke.")
    if side == "random":
        side = secrets.choice(("white", "black"))
    difficulty = data.get("momoDifficulty", 2)
    if type(difficulty) is not int or not 1 <= difficulty <= 5:
        raise Problem("Momo-Stufe 1 bis 5 erwartet.")
    version = current_app.extensions["momo"].active() if level == "momo" else None
    opponent = "Momo" if version else "Computer"
    white, black = ("Du", opponent) if side == "white" else (opponent, "Du")
    uid = uuid4().hex
    current()  # Settle an expired game before replacing the active slot.
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute("SELECT * FROM games WHERE owner=? AND active=1", (session["owner"],)).fetchone()
        if data.get("id") != (old["id"] if old else None):
            raise Problem(STALE, 409)
        if old:
            check_version(old, data)
            timer = clock.snapshot(old)
            if timer:
                timer["running"] = None
            conn.execute("UPDATE games SET active=0, clock=? WHERE id=?",
                         (json.dumps(timer) if timer else None, old["id"]))
        timer = clock.create(data.get("timeControl"))
        conn.execute("""INSERT INTO games(id,owner,initial,moves,color,level,white,black,active,
                        model_version,momo_difficulty,clock) VALUES (?,?,?,'',?,?,?,?,1,?,?,?)""",
                     (uid, session["owner"], chess.STARTING_FEN, side, level, white, black, version,
                      difficulty, json.dumps(timer) if timer else None))
    return describe(owned(uid)), 201


@api.get("/api/games/<uid>")
def get_game(uid):
    try:
        ply = int(request.args["ply"]) if "ply" in request.args else None
    except ValueError:
        raise Problem("Ungültige Zugnummer.") from None
    return describe(owned(uid), ply)


@api.get("/api/games/<uid>/legal")
def get_legal(uid):
    game = owned(uid)
    return dict(version=game["version"], legal=legal(restore(game)) if game["active"]
                and not game["result"] else [])


@api.post("/api/games/<uid>/<action>")
def change(uid, action):
    data = body()
    game = owned(uid, check_time=False)
    check_version(game, data)
    if game["result"]:
        raise Problem("Die Partie ist beendet.", 409)
    timer = clock.snapshot(game)
    if clock.expired(timer):
        return describe(settle(game))
    board = restore(game)
    details = {}
    removed = []
    human = color(board.turn) == game["color"]
    if action in ("move", "claim", "ai") and human == (action == "ai"):
        raise Problem("Falsche Zugreihenfolge.", 409)
    if action == "move":
        play(board, data.get("uci"))
    elif action == "ai":
        settings = current_app.config
        timer = clock.snapshot(game)
        if clock.expired(timer):
            return describe(settle(game))
        if game["level"] == "momo":
            engine = current_app.extensions["momo"].engine(game["model_version"])
            difficulty = game["momo_difficulty"]
            seconds = clock.budget(settings["MOMO_SECONDS"], timer, difficulty)
            config = EngineConfig("momo", seconds, "momo", settings["MOMO_TEMPERATURE"],
                                  settings["MOMO_SEED"], difficulty)
            move, details = engine.decide(board.copy(), config)
        else:
            config = EngineConfig(game["level"], clock.budget(settings["AI_SECONDS"], timer))
            engine = settings.get("ENGINE") or MinimaxEngine()
            move = engine.choose_move(board.copy(), config)
        timer = clock.snapshot(game)
        if clock.expired(timer):
            return describe(settle(game))
        play(board, move.uci())
    elif action == "undo":
        count = 2 if human else 1
        if len(board.move_stack) < count:
            raise Problem("Noch kein eigener Zug.", 422)
        for _ in range(count):
            board.pop()
            removed.append(color(board.turn))
    elif action not in ("resign", "claim"):
        raise Problem("Unbekannte Aktion.", 404)

    if action == "resign":
        result, reason = ("0-1" if game["color"] == "white" else "1-0"), "Aufgabe"
    else:
        result, reason = outcome(board, claim=action == "claim")
    moves = " ".join(move.uci() for move in board.move_stack)
    clock_json = clock.update(timer, action, color(board.turn), bool(result), removed)
    # No database lock during search. Only one request can commit this version.
    with db() as conn:
        updated = conn.execute("""UPDATE games SET moves=?, version=version+1, result=?, reason=?, clock=?
                                  WHERE id=? AND active=1 AND version=? AND result IS NULL""",
                               (moves, result, reason, clock_json, uid, game["version"]))
        if updated.rowcount != 1:
            raise Problem(STALE, 409)
        state = owned(uid, check_time=False)
    return {**describe(state), **details}


@api.get("/api/games")
def archive():
    current()
    rows = db().execute("""SELECT g.id,white,black,created,result,reason,level,p.name AS profile
                           FROM games g LEFT JOIN profiles p ON g.profile=p.id
                           WHERE g.owner=? AND result IS NOT NULL
                           ORDER BY created DESC,g.rowid DESC""", (session["owner"],))
    return jsonify([dict(row) for row in rows])


@api.get("/api/games/<uid>/pgn")
def export(uid):
    game = owned(uid)
    pgn = chess.pgn.Game.from_board(restore(game))
    if game["headers"]:
        pgn.headers.update(json.loads(game["headers"]))
    else:
        pgn.headers.update(Event="Rochade", Site="Lokal", Date=game["created"][:10].replace("-", "."))
        timer = clock.snapshot(game)
        pgn.headers["TimeControl"] = f"{timer['seconds']}+{timer['increment']}" if timer else "-"
        if game["reason"] and game["reason"].startswith("Zeitüberschreitung"):
            pgn.headers["Termination"] = "time forfeit"
        if game["level"] == "momo":
            pgn.headers["MomoDifficulty"] = str(game["momo_difficulty"])
    pgn.headers.update(White=game["white"], Black=game["black"], Result=game["result"] or "*")
    return Response(str(pgn) + "\n", content_type="application/x-chess-pgn; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="rochade-{uid}.pgn"'})
