"""Strict, consuming PGN reader. python-chess validates SAN and every position."""
import hashlib
import json
import re
from uuid import uuid4

import chess

from . import Problem
from .game_service import color

TOKEN = re.compile(
    r'(?P<space>\s+|\{[^{}]*\}|;[^\n]*|^%[^\n]*)'
    r'|(?P<tag>\[(?P<name>[A-Za-z0-9_]+)\s+"(?P<value>[^"\r\n\\]*)"\s*\])'
    r'|(?P<result>1/2-1/2|1-0|0-1|\*)'
    r'|(?P<number>[0-9]+\.(?:\.\.)?)|(?P<nag>\$[0-9]+|[!?]{1,2})'
    r'|(?P<open>\()|(?P<close>\))|(?P<move>[^\s(){}\[\];$!?]+)',
    re.MULTILINE,
)


def records(text):
    pos = 0
    tokens = []
    while pos < len(text):
        match = TOKEN.match(text, pos)
        if not match:
            raise ValueError(f"Ungültige Eingabe bei Zeichen {pos + 1}.")
        pos = match.end()
        if match.lastgroup == "space":
            continue
        tokens.append(match)
        if match.lastgroup == "result":
            yield tokens
            tokens = []
    if tokens:
        raise ValueError("Ergebnis am Partieende fehlt.")


def validate(tokens, name):
    headers = {}
    it = iter(tokens)
    token = next(it)
    while token.lastgroup == "tag":
        key = token["name"]
        if key in headers:
            raise ValueError(f"Doppelter Header {key}.")
        headers[key] = token["value"]
        token = next(it)
    if headers.get("Variant", "Standard") not in ("Standard", "Chess", "Normal"):
        raise ValueError("Nur Standardschach wird unterstützt.")
    if headers.get("SetUp", "1" if "FEN" in headers else "0") != str(int("FEN" in headers)):
        raise ValueError("SetUp und FEN passen nicht zusammen.")
    result = tokens[-1].group()
    if headers.get("Result", result) != result:
        raise ValueError("Ergebnis und Result-Header widersprechen sich.")
    players = [side for side in ("White", "Black")
               if headers.get(side, "").strip().casefold() == name.casefold()]
    if len(players) != 1:
        raise ValueError(f"„{name}“ muss genau einmal als White oder Black vorkommen.")
    side = players[0].lower()
    initial = headers.get("FEN", chess.STARTING_FEN)
    if len(initial.split()) != 6:
        raise ValueError("Die FEN muss sechs Felder enthalten.")
    board = chess.Board(initial)
    if not board.is_valid() or board.fullmove_number > 1_000_000 or board.halfmove_clock > 1_000_000:
        raise ValueError("Ungültige Ausgangsstellung.")
    initial = board.fen()
    examples = []
    variations = []
    pending = False
    last_move = False
    for item in [token, *it]:
        kind, raw = item.lastgroup, item.group()
        if kind == "tag":
            raise ValueError("Unerwarteter Header. Fehlt ein Ergebnis?")
        if kind == "number":
            if pending or int(raw.split(".")[0]) != board.fullmove_number or (
                    raw.endswith("...") and board.turn == chess.WHITE):
                raise ValueError(f"Falsche Zugnummer {raw[:20]}.")
            pending = True
        elif kind == "nag":
            if not last_move or pending:
                raise ValueError("Annotation ohne Zug.")
        elif kind == "open":
            if not last_move or pending or len(variations) >= 16:
                raise ValueError("Ungültige oder zu tief verschachtelte Variante.")
            variations.append(board)
            board = board.copy()
            board.pop()
            last_move = False
        elif kind == "close":
            if not variations or pending or not last_move:
                raise ValueError("Fehlerhafte Variante.")
            board = variations.pop()
        elif kind == "move":
            if board.is_game_over():
                raise ValueError("Weiterer Zug nach Partieende.")
            if len(raw) > 12:
                raise ValueError(f"Ungültiger Zug „{raw[:20]}“.")
            raw = raw.replace("0", "O")
            try:
                move = board.parse_san(raw)
            except ValueError:
                raise ValueError(f"Illegaler oder unbekannter Zug {board.fullmove_number}. {raw}") from None
            if move not in board.legal_moves or raw != board.san(move):
                raise ValueError(f"Ungültige SAN „{raw}“, erwartet „{board.san(move)}“.")
            if not variations and color(board.turn) == side:
                examples.append((board.fen(), move.uci(), board.fullmove_number, side, result))
            board.push(move)
            last_move, pending = True, False
    if pending or variations or not board.move_stack:
        raise ValueError("Leere oder unvollständige Zugfolge.")
    if board.is_game_over() and board.result() != result:
        raise ValueError("Ergebnis passt nicht zur Endstellung.")
    moves = " ".join(m.uci() for m in board.move_stack)
    digest = hashlib.sha256(f"{initial}|{side}|{moves}".encode()).hexdigest()
    return headers, initial, side, result, moves, digest, examples


def import_pgn(conn, owner, profile, data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        raise Problem("Bitte eine UTF-8-kodierte PGN-Datei wählen.", 422) from None
    if any(ord(c) < 32 and c not in "\r\n\t" for c in text):
        raise Problem("Unerlaubte Steuerzeichen in der Datei.", 422)
    count = added = positions = 0
    try:
        for record in records(text):
            headers, initial, side, result, moves, digest, examples = validate(record, profile["name"])
            uid = uuid4().hex
            inserted = conn.execute("""INSERT INTO games
                (id,owner,initial,moves,color,result,reason,white,black,profile,digest,headers)
                VALUES (?,?,?,?,?,?,'PGN-Import',?,?,?,?,?)
                ON CONFLICT(profile,digest) DO NOTHING""",
                (uid, owner, initial, moves, side, result, headers.get("White", "?"),
                 headers.get("Black", "?"), profile["id"], digest, json.dumps(headers)))
            count += 1
            if inserted.rowcount:
                added += 1
                conn.executemany("INSERT INTO examples VALUES (?,?,?,?,?,?,?)",
                                 [(profile["id"], uid, *row) for row in examples])
                positions += len(examples)
    except (ValueError, OverflowError) as exc:
        raise Problem(f"Partie {count + 1} – {str(exc)[:180]} Import abgebrochen.", 422) from None
    if not count:
        raise Problem("Keine PGN-Partien gefunden.", 422)
    return dict(imported=added, duplicates=count-added, examples=positions)
