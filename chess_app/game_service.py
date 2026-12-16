import chess

from . import Problem
from . import clock

REASONS = {
    chess.Termination.CHECKMATE: "Schachmatt",
    chess.Termination.STALEMATE: "Patt",
    chess.Termination.INSUFFICIENT_MATERIAL: "Unzureichendes Mattmaterial",
    chess.Termination.SEVENTYFIVE_MOVES: "75-Züge-Regel",
    chess.Termination.FIVEFOLD_REPETITION: "Fünffache Stellungswiederholung",
    chess.Termination.FIFTY_MOVES: "50-Züge-Regel",
    chess.Termination.THREEFOLD_REPETITION: "Dreifache Stellungswiederholung",
}
LEVELS = {"easy": "Anfänger", "normal": "Normal", "hard": "Fortgeschritten"}
POINTS = {"p": 1, "n": 3, "b": 3, "r": 5, "q": 9, "k": 0}


def color(side):
    return "white" if side else "black"


def restore(game):
    board = chess.Board(game["initial"])
    for uci in game["moves"].split():
        board.push_uci(uci)
    return board


def play(board, uci):
    if not isinstance(uci, str) or len(uci) not in (4, 5):
        raise Problem("Zug im UCI-Format erwartet.")
    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        raise Problem("Ungültiges Zugformat.") from None
    if board.is_game_over() or move not in board.legal_moves:
        raise Problem("Dieser Zug ist nicht erlaubt.", 422)
    board.push(move)


def outcome(board, claim=False):
    end = board.outcome(claim_draw=claim)
    if end:
        return end.result(), REASONS[end.termination]
    if claim:
        raise Problem("Kein Remisanspruch.", 422)
    return None, None


def rook_move(board, move):
    if not board.is_castling(move):
        return None
    rank = "1" if board.turn else "8"
    src, dst = ("h", "f") if board.is_kingside_castling(move) else ("a", "d")
    return src + rank + dst + rank


def legal(board):
    targets = []
    for move in board.legal_moves:
        target = dict(uci=move.uci(), capture=board.is_capture(move))
        if rook := rook_move(board, move):
            target["rook"] = rook
        targets.append(target)
    return targets


def describe(game, ply=None):
    board = chess.Board(game["initial"])
    moves = game["moves"].split()
    if ply is None:
        ply = len(moves)
    if not 0 <= ply <= len(moves):
        raise Problem("Unbekannte Zugnummer.")
    notation = []
    captures = {"white": [], "black": []}
    view = board.copy(stack=False)
    for index, uci in enumerate(moves):
        move = board.parse_uci(uci)
        side = color(board.turn)
        entry = dict(number=board.fullmove_number, side=side, san=board.san(move), uci=uci,
                     rook=rook_move(board, move), captured=None)
        notation.append(entry)
        if board.is_capture(move):
            victim = move.to_square
            if board.is_en_passant(move):
                victim += -8 if board.turn else 8
            entry["captured"] = board.piece_at(victim).symbol()
            if index < ply:
                captures[side].append(entry["captured"])
        board.push(move)
        if index + 1 == ply:
            view = board.copy(stack=False)

    pieces = {chess.square_name(s): p.symbol() for s, p in view.piece_map().items()}
    advantage = sum(POINTS[p.lower()] * (1 if p.isupper() else -1) for p in pieces.values())
    live = bool(game["active"] and not game["result"] and ply == len(moves))
    human = game["color"] == color(view.turn)
    check = chess.square_name(view.king(view.turn)) if view.is_check() else None
    return dict(id=game["id"], version=game["version"], color=game["color"],
                modelVersion=game["model_version"] if game["level"] == "momo" else None,
                momoDifficulty=game["momo_difficulty"] if game["level"] == "momo" else None,
                clock=clock.snapshot(game),
                level=game["level"], white=game["white"], black=game["black"],
                result=game["result"], reason=game["reason"], live=live, turn=color(view.turn),
                fen=view.fen(), pieces=pieces, check=check, captures=captures, advantage=advantage,
                history=notation, ply=ply, legal=legal(board) if live and human else [],
                canClaim=live and human and board.can_claim_draw(),
                canUndo=live and len(moves) >= (2 if human else 1))
