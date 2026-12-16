"""Shared legal-candidate representation for training and live inference."""
import time

import chess

from .style import balance, key, loose, phase, targets
from .corpus import ROOT, decisions, read
from ..engines.evaluation import evaluate, VALUE

NAMES = ("piece src dst capture victim check mate promo castle center develop material "
         "escape attacked exposed undefended shield mobility phase number white eval delta "
         "repeat attack risk ignored allow_mate bad_trade king_open miss_mate miss_gain "
         "file rank distance in_check").split()
INDEX = {name: i for i, name in enumerate(NAMES)}
ERRORS = "exposed ignored allow_mate bad_trade king_open miss_mate miss_gain".split()
PHASES = ["opening", "middle", "end"]


def shield(board, side):
    return chess.popcount(chess.BB_KING_ATTACKS[board.king(side)] & board.pawns & board.occupied_co[side])


def mate_reply(board, deadline):
    for reply in board.legal_moves:
        if time.perf_counter() >= deadline:
            raise TimeoutError
        if board.gives_check(reply):
            board.push(reply)
            mate = board.is_checkmate()
            board.pop()
            if mate:
                return True
    return False


def candidates(board, deadline=float("inf")):
    side = board.turn
    stage = PHASES.index(phase(board))
    score, material = evaluate(board), balance(board, side)
    danger, cover = loose(board, side), shield(board, side)
    rows = []
    moves = list(board.legal_moves)
    for move in moves:
        if time.perf_counter() >= deadline:
            raise TimeoutError
        src, dst = move.from_square, move.to_square
        piece = board.piece_type_at(src)
        victim = 100 if board.is_en_passant(move) else VALUE[board.piece_type_at(dst) or 0]
        after = board.copy(stack=False)
        after.push(move)
        check, mate = after.is_check(), after.is_checkmate()
        attacked = after.is_attacked_by(not side, dst)
        undefended = not after.is_attacked_by(side, dst)
        exposed = attacked and undefended
        cheap = min((VALUE[after.piece_type_at(a)] or 2000
                     for a in after.attackers(not side, dst)), default=2000)
        risk = max(0, VALUE[move.promotion or piece] - victim - (0 if undefended else cheap)) if attacked else 0
        new_cover = shield(after, side)
        rows.append([piece, src, dst, bool(victim), victim, check, mate, move.promotion or 0,
                     board.is_castling(move), dst in (27, 28, 35, 36),
                     piece in (2, 3) and chess.square_rank(src) == (0 if side else 7),
                     material, board.is_attacked_by(not side, src) and not attacked,
                     attacked, exposed, undefended, new_cover, chess.popcount(after.attacks_mask(dst) &
                     ~after.occupied_co[side]), stage, board.fullmove_number, side, score,
                     -evaluate(after)-score, len(board.move_stack) >= 2 and board.move_stack[-2].to_square == src,
                     chess.popcount(targets(after, side, dst)), risk,
                     bool(danger & loose(after, side)), mate_reply(after, deadline),
                     bool(victim and risk > 0), new_cover < cover, False, False,
                     chess.square_file(dst), chess.square_rank(dst) if side else 7-chess.square_rank(dst),
                     chess.square_distance(src, dst), board.is_check()])
    has_mate = any(r[INDEX["mate"]] for r in rows)
    best_gain = max((r[4]-r[25] for r in rows), default=0)
    for r in rows:
        r[INDEX["miss_mate"]] = has_mate and not r[INDEX["mate"]]
        r[INDEX["miss_gain"]] = best_gain >= 300 and r[4]-r[25] < best_gain-150
    return [m.uci() for m in moves], rows


def extract(games, root=ROOT):
    import numpy as np
    groups = []
    cache = root / "processed/features-v1"
    cache.mkdir(parents=True, exist_ok=True)
    for index, game in enumerate(games):
        path = cache / (game["id"] + "-" + game["side"] + ".npz")
        if not path.exists():
            matrices, sizes, labels, ucis, keys = [], [], [], [], []
            for board, move in decisions(game):
                moves, values = candidates(board)
                matrices.extend(values)
                sizes.append(len(moves))
                labels.append(moves.index(move.uci()))
                ucis.extend(moves)
                keys.append(key(board))
            tmp = path.with_suffix(".tmp.npz")
            np.savez_compressed(tmp, x=np.asarray(matrices, dtype="float32"), sizes=sizes,
                                labels=labels, moves=ucis, keys=keys)
            tmp.replace(path)
        with np.load(path, allow_pickle=False) as data:
            matrix, moves = data["x"], data["moves"].tolist()
            start = 0
            for n, y, fen in zip(data["sizes"].tolist(), data["labels"].tolist(), data["keys"].tolist()):
                groups.append(dict(game=game["id"], side=game["side"], fen=fen, y=y,
                                   moves=moves[start:start+n], x=matrix[start:start+n]))
                start += n
        if index % 10 == 0:
            print(f"Merkmale {index+1}/{len(games)}", flush=True)
    return groups


if __name__ == "__main__":
    print(len(extract(read(ROOT / "processed/games.json"))))
