from collections import Counter, defaultdict
from statistics import mean

import chess

from .corpus import ROOT, read, save, split
from ..engines.evaluation import VALUE


def key(board):
    return " ".join(board.fen().split()[:4])


def phase(board):
    power = sum(chess.popcount(board.pieces_mask(k, c)) * VALUE[k]
                for c in chess.COLORS for k in (2, 3, 4, 5))
    return "end" if power <= 2600 else "opening" if board.fullmove_number <= 10 else "middle"


def balance(b, side):
    return sum(VALUE[k] * (chess.popcount(b.pieces_mask(k, side)) -
                           chess.popcount(b.pieces_mask(k, not side))) for k in range(1, 6))


def loose(b, side):
    """Attacked, undefended non-king pieces, using geometric attacks."""
    return {sq for sq in chess.scan_forward(b.occupied_co[side] & ~b.kings)
            if b.is_attacked_by(not side, sq) and not b.is_attacked_by(side, sq)}


def targets(b, side, sq):
    return b.attacks_mask(sq) & b.occupied_co[not side] & ~b.pawns


def stats(games):
    counts = defaultdict(Counter)
    first, replies, lines = Counter(), defaultdict(Counter), Counter()
    end_adv, castles, elos = Counter(), [], []
    for g in games:
        b = chess.Board(g["fen"])
        side = g["side"] == "white"
        counts["results"][g["outcome"]] += 1
        counts[g["side"]][g["outcome"]] += 1
        counts["time"][g["tc"]] += 1
        counts["termination"][g["reason"]] += 1
        elos.append([g["date"], g["elo"], g["tc"]])
        prefix, opportunity, converted = [], False, False
        for ply, uci in enumerate(g["moves"]):
            move = chess.Move.from_uci(uci)
            if ply < 6:
                prefix.append(b.san(move))
            if b.turn != side:
                b.push(move)
                continue
            stage = phase(b)
            c = counts[stage]
            c["moves"] += 1
            if g["fen"] == chess.STARTING_FEN:
                if ply == 0:
                    first[prefix[0]] += 1
                elif ply == 1:
                    replies[prefix[0]][prefix[1]] += 1
            piece = b.piece_type_at(move.from_square)
            counts[stage+"_pieces"][chess.piece_symbol(piece)] += 1
            counts[stage+"_dest"][chess.square_name(move.to_square)] += 1
            legal = list(b.legal_moves)
            capture = b.is_capture(move)
            c["capture"] += capture
            c["capture_possible"] += any(b.is_capture(m) for m in legal)
            c["check_possible"] += any(b.gives_check(m) for m in legal)
            c["check"] += b.gives_check(move)
            c["center"] += move.to_square in (27, 28, 35, 36)
            c["develop"] += piece in (2, 3) and chess.square_rank(move.from_square) == (0 if side else 7)
            c["repeat"] += ply >= 2 and b.move_stack[-2].to_square == move.from_square
            c["promotion"] += bool(move.promotion)
            c["king"] += piece == chess.KING
            if any(b.is_castling(m) for m in legal):
                opportunity = True
                c["castle_possible"] += 1
            if b.is_castling(move):
                castles.append(b.fullmove_number)
                c["castle"] += 1
            if stage == "end" and not converted and balance(b, side) >= 300:
                end_adv[g["outcome"]] += 1
                converted = True
            under = loose(b, side)
            threatened = b.is_attacked_by(not side, move.from_square)
            c["threat"] += bool(under)
            c["in_check"] += b.is_check()
            c["moved_attacked"] += threatened
            c["exchange"] += capture and ply > 0 and move.to_square == b.peek().to_square
            b.push(move)
            after = loose(b, side)
            c["resolved"] += bool(under) and not after
            c["offered"] += move.to_square in after and not capture and piece != chess.PAWN
            c["attack"] += bool(targets(b, side, move.to_square))
            c["center_control"] += sum(b.is_attacked_by(side, x) for x in (27, 28, 35, 36))
            c["king_shield"] += chess.popcount(chess.BB_KING_ATTACKS[b.king(side)] & b.pawns & b.occupied_co[side])
            c["mate"] += b.is_checkmate()
            c["stalemate"] += b.is_stalemate()
        if len(prefix) == 6:
            lines[" ".join(prefix)] += 1
        counts["castling"]["eligible"] += opportunity
    return dict(counts=counts, games=len(games), decisions=sum(g["own"] for g in games),
                avg_plies=round(mean(len(g["moves"]) for g in games), 2), elo=elos,
                avg_elo=round(mean(g["elo"] for g in games)), first=dict(first.most_common()),
                replies={k: dict(v.most_common()) for k, v in sorted(replies.items(), key=lambda p:-p[1].total())},
                lines=dict(lines.most_common(12)), castle_count=len(castles),
                castle_move=round(mean(castles), 1) if castles else None, end_advantage=end_adv)


def book(games):
    entries = {}
    for g in games:
        board = chess.Board(g["fen"])
        for uci in g["moves"][:20]:
            if board.turn == (g["side"] == "white"):
                entry = entries.setdefault(key(board), dict(side=g["side"], moves=Counter(), previous=Counter()))
                entry["moves"][uci] += 1
                entry["previous"][board.peek().uci() if board.move_stack else "-"] += 1
            board.push_uci(uci)
    return entries


def prepare(games, root=ROOT):
    summary = stats(games)
    save(root / "reports/style.json", summary)
    opening = book(split(games)[0])
    save(root / "processed/book.json", opening)
    print(summary["counts"]["results"], summary["first"], len(opening), flush=True)
    return summary, opening


if __name__ == "__main__":
    prepare(read(ROOT / "processed/games.json"))
