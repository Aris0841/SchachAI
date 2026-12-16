"""Resumable Stockfish measurements, separate from the playing engine."""
import os
import shutil
import sqlite3
import time
from collections import Counter
from statistics import mean

import chess
import chess.engine

from .corpus import ROOT, decisions, read, save
from .install_stockfish import local_path
from .style import balance, loose, phase


def find_engine(path=None):
    if path:
        return shutil.which(str(path))
    local = local_path()
    return shutil.which(os.getenv("STOCKFISH_PATH", "stockfish")) or (str(local) if local and local.is_file() else None)


def measure(engine, db, tag, board, side, limit):
    fen = board.fen()
    hit = db.execute("SELECT cp,mate,best FROM scores WHERE tag=? AND fen=?", (tag, fen)).fetchone()
    if not hit:
        info = engine.analyse(chess.Board(fen), limit, game=object())
        score = info["score"].pov(chess.WHITE)
        pv = info.get("pv", [])
        hit = (score.score(), score.mate(), pv[0].uci() if pv else None)
        db.execute("INSERT OR REPLACE INTO scores VALUES (?,?,?,?,?)", (tag, fen, *hit))
    cp, mate, best = hit
    sign = 1 if side else -1
    return dict(cp=None if cp is None else sign*cp, mate=None if mate is None else sign*mate, best=best)


def classify(a, b):
    if a["cp"] is None or b["cp"] is None:
        if (a["mate"] or 0) > 0 and b["mate"] is not None and b["mate"] >= 0:
            return "mate_kept", None
        if (a["mate"] or 0) > 0:
            return "mate_missed", None
        if (b["mate"] or 0) < 0 and a["mate"] is None:
            return "mate_allowed", None
        return "mate_other", None
    loss = max(0, a["cp"] - b["cp"])
    return ("blunder" if loss >= 200 else "mistake" if loss >= 100 else
            "inaccuracy" if loss >= 50 else "ok"), loss


def summarize(rows):
    losses = [r["loss"] for r in rows if r["loss"] is not None]
    return dict(n=len(rows), scored=len(losses), cpl=round(mean(losses), 1) if losses else None,
                types=Counter(r["type"] for r in rows),
                **{k: sum(r[k] for r in rows) for k in
                   ("hang", "ignored", "lost_lead", "winning", "bad_winning")})


def analyze(games, root=ROOT, path=None, nodes=4000, threads=1, depth=None):
    exe = find_engine(path)
    if not exe:
        return {"available": False, "reason": "Stockfish nicht gefunden"}
    limit = chess.engine.Limit(depth=depth) if depth else chess.engine.Limit(nodes=nodes)
    engine = chess.engine.SimpleEngine.popen_uci(exe)
    db = sqlite3.connect(root / "processed/cache.sqlite")
    try:
        engine.configure({"Threads": max(1, min(4, threads)), "Hash": 32})
        tag = f"{engine.id['name']} {limit} threads={threads}"
        db.execute("""CREATE TABLE IF NOT EXISTS scores(tag TEXT,fen TEXT,cp INTEGER,
                      mate INTEGER,best TEXT,PRIMARY KEY(tag,fen))""")
        total = sum(g["own"] for g in games)
        rows = []
        start = time.monotonic()
        for g in games:
            for board, move in decisions(g):
                side = board.turn
                after = board.copy(stack=False)
                after.push(move)
                a = measure(engine, db, tag, board, side, limit)
                b = measure(engine, db, tag, after, side, limit)
                kind, loss = classify(a, b)
                poor = (loss or 0) >= 100 or kind in ("mate_allowed", "mate_missed")
                winning = (a["cp"] or 0) >= 300 or (a["mate"] or 0) > 0
                attack = loose(board, side)
                remains = loose(after, side)
                reply = chess.Move.from_uci(b["best"]) if b["best"] else None
                hang = bool(reply and reply.to_square in remains and
                            after.piece_type_at(reply.to_square) != chess.PAWN and poor)
                lead = balance(board, side) >= 300
                if reply:
                    after.push(reply)
                rows.append(dict(game=g["id"], ply=len(board.move_stack), phase=phase(board),
                                 uci=move.uci(), before=a, after=b, type=kind, loss=loss, hang=hang,
                                 ignored=poor and bool(attack & remains), winning=winning,
                                 bad_winning=poor and winning, lost_lead=lead and balance(after, side) <= 0))
                n = len(rows)
                if n % 50 == 0 or n == total:
                    db.commit()
                    eta = (time.monotonic()-start) * (total-n) / n
                    print(f"{tag} {n}/{total} ({100*n/total:.1f} %) Rest ca. {eta:.0f} s", flush=True)
        save(root / "processed/quality.json", rows)
        report = dict(available=True, engine=tag, all=summarize(rows),
                      phases={p: summarize([r for r in rows if r["phase"] == p])
                              for p in ("opening", "middle", "end")})
        save(root / "reports/quality.json", report)
        return report
    finally:
        db.commit()
        db.close()
        engine.quit()


if __name__ == "__main__":
    print(analyze(read(ROOT / "processed/games.json")))
