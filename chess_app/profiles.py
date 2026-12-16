import sqlite3
from uuid import uuid4

from flask import Blueprint, jsonify, request, session

from . import Problem
from .database import db
from .pgn_importer import import_pgn
from .routes import body

profiles = Blueprint("profiles", __name__, url_prefix="/api/profiles")


@profiles.get("")
def list_profiles():
    rows = db().execute("""SELECT p.id,p.name,count(g.id) AS games
                           FROM profiles p LEFT JOIN games g ON p.id=g.profile
                           WHERE p.owner=? GROUP BY p.id ORDER BY p.rowid""", (session["owner"],))
    return jsonify([dict(row) for row in rows])


def find(uid):
    profile = db().execute("SELECT * FROM profiles WHERE owner=? AND id=?",
                           (session["owner"], uid)).fetchone()
    if profile is None:
        raise Problem("Profil nicht gefunden.", 404)
    return profile


@profiles.post("")
@profiles.patch("/<uid>")
def save(uid=None):
    name = body().get("name")
    if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 80
            or not name.isprintable() or name.strip() == "?"):
        raise Problem("Bitte einen gültigen Spielernamen eingeben (1–80 Zeichen).")
    name = name.strip()
    try:
        with db() as conn:
            if uid:
                find(uid)
                conn.execute("UPDATE profiles SET name=? WHERE id=?", (name, uid))
            else:
                uid = uuid4().hex
                conn.execute("INSERT INTO profiles VALUES (?,?,?)", (uid, session["owner"], name))
    except sqlite3.IntegrityError:
        raise Problem("Dieses Profil existiert bereits.", 409) from None
    return dict(id=uid, name=name), 201 if request.method == "POST" else 200


@profiles.delete("/<uid>")
def remove(uid):
    with db() as conn:
        find(uid)
        conn.execute("DELETE FROM profiles WHERE id=?", (uid,))
    return dict(deleted=True)


@profiles.post("/<uid>/import")
def upload(uid):
    file = request.files.get("file")
    if not file or not file.filename.lower().endswith(".pgn"):
        raise Problem("Bitte eine .pgn-Datei auswählen.")
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        return import_pgn(conn, session["owner"], find(uid), file.read())
