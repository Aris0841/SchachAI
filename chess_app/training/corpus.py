import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import chess

from ..pgn_importer import records, validate

ROOT = Path(__file__).resolve().parents[2] / "data/players/momo"
ACCOUNT = "FluorescentParallel"
REQUIRED = "Event Site Date Round White Black Result WhiteElo BlackElo TimeControl".split()


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix("." + uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def parse_one(text):
    games = list(records(text))
    if len(games) != 1:
        raise ValueError("Keine eindeutige Partie")
    h, initial, side, result, moves, _, examples = validate(games[0], ACCOUNT)
    missing = [k for k in REQUIRED if h.get(k, "").strip() in {"", "?"}]
    if missing:
        raise ValueError("Fehlende Angaben " + ", ".join(missing))
    if result == "*" or not examples:
        raise ValueError("Kein Endergebnis oder keine eigene Entscheidung")
    if not re.fullmatch(r"[1-9]\d*(?:\+\d+)?", h["TimeControl"]):
        raise ValueError("Ungültige Bedenkzeit")
    for key in ("WhiteElo", "BlackElo"):
        if not h[key].isdigit() or not 1 <= int(h[key]) <= 4000:
            raise ValueError("Ungültige Elo")
    date = datetime.strptime(h["Date"], "%Y.%m.%d").date().isoformat()
    end = h.get("EndTime", "0:00:00").split()[0]
    time = datetime.strptime(end, "%H:%M:%S").time().isoformat()
    termination = h.get("Termination", "").lower()
    reason = next((name for word, name in [
        ("mattsetzen", "Material"), ("schachmatt", "Matt"), ("aufgabe", "Aufgabe"),
        ("verlassen", "Verlassen"), ("zeit", "Zeit"), ("patt", "Patt"),
        ("wiederholung", "Wiederholung")] if word in termination), "Sonstige")
    digest = hashlib.sha256(f"{initial}|{moves}".encode()).hexdigest()
    win = "1-0" if side == "white" else "0-1"
    return dict(id=digest, side=side, fen=initial, moves=moves.split(), result=result,
                outcome="D" if result == "1/2-1/2" else "W" if result == win else "L",
                elo=int(h[side.title()+"Elo"]), opponent_elo=int(h[("Black" if side == "white" else "White")+"Elo"]),
                tc=h["TimeControl"], date=date, time=time, reason=reason, own=len(examples),
                missing_optional=[x for x in ("EndTime", "Termination") if x not in h])


def validate_files(root=ROOT):
    games, excluded, seen, files = [], [], {}, {}
    total = 0
    for path in sorted((root / "raw").iterdir()):
        if path.suffix.lower() != ".pgn":
            continue
        data = path.read_bytes()
        files[path.name] = hashlib.sha256(data).hexdigest()
        text = data.decode("utf-8-sig")
        # A corrupt record must not consume the next game's headers.
        for n, part in enumerate(re.split(r"(?m)(?=^\[Event\s)", text.strip()), 1):
            if not part.strip():
                continue
            total += 1
            label = f"{path.name} #{n-1 if text.strip().startswith('[Event ') else n}"
            try:
                game = parse_one(part)
                if game["id"] in seen:
                    raise ValueError("Duplikat von " + seen[game["id"]])
                seen[game["id"]] = label
                games.append(dict(game, source=label))
            except (ValueError, IndexError, OverflowError) as exc:
                excluded.append(dict(source=label, reason=str(exc)))
    games.sort(key=lambda g: (g["date"], g["time"], g["source"]))
    report = dict(files=files, total=total, valid=len(games), excluded=excluded,
                  own=sum(g["own"] for g in games), colors=Counter(g["side"] for g in games),
                  positions=sum(g["fen"] != chess.STARTING_FEN for g in games),
                  optional={g["source"]: g["missing_optional"] for g in games if g["missing_optional"]})
    save(root / "reports/validation.json", report)
    save(root / "processed/games.json", games)
    print(json.dumps(report, ensure_ascii=False)[:1500], flush=True)
    return games


def split(games):
    n = len(games)
    if n < 5:
        raise ValueError("Mindestens fünf unterschiedliche Partien erforderlich.")
    k = max(1, round(n * .1))
    return games[:-2*k], games[-2*k:-k], games[-k:]


def decisions(game):
    board = chess.Board(game["fen"])
    for uci in game["moves"]:
        move = chess.Move.from_uci(uci)
        if board.turn == (game["side"] == "white"):
            yield board, move
        board.push(move)


if __name__ == "__main__":
    validate_files()
