import secrets
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL,
    UNIQUE(owner, name COLLATE NOCASE)
);
CREATE TABLE IF NOT EXISTS games (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0,
    initial TEXT NOT NULL, moves TEXT NOT NULL, color TEXT NOT NULL,
    level TEXT, result TEXT, reason TEXT, active INTEGER DEFAULT 0,
    white TEXT NOT NULL, black TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
    profile TEXT REFERENCES profiles(id) ON DELETE CASCADE,
    digest TEXT, headers TEXT,
    UNIQUE(profile, digest)
);
CREATE UNIQUE INDEX IF NOT EXISTS current_game ON games(owner) WHERE active=1;
CREATE INDEX IF NOT EXISTS archive ON games(owner, created);
CREATE TABLE IF NOT EXISTS examples (
    player_id TEXT REFERENCES profiles(id) ON DELETE CASCADE,
    game_id TEXT REFERENCES games(id) ON DELETE CASCADE,
    fen TEXT NOT NULL, uci TEXT NOT NULL, move_number INTEGER NOT NULL,
    color TEXT NOT NULL, result TEXT NOT NULL,
    PRIMARY KEY (game_id, move_number)
);
"""


def db():
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        g.db = conn
    return g.db


def init_db(app):
    @app.teardown_appcontext
    def close_db(_error):
        if (conn := g.pop("db", None)) is not None:
            conn.close()

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    with app.app_context(), db() as conn:
        conn.executescript(SCHEMA)
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(games)")}
        for name, spec in (("model_version", "INTEGER"), ("clock", "TEXT"),
                           ("momo_difficulty", "INTEGER NOT NULL DEFAULT 2")):
            if name not in columns:
                conn.execute(f"ALTER TABLE games ADD COLUMN {name} {spec}")
        conn.execute("INSERT OR IGNORE INTO settings VALUES ('secret', ?)", (secrets.token_hex(32),))
        app.secret_key = conn.execute("SELECT value FROM settings WHERE key='secret'").fetchone()[0]
