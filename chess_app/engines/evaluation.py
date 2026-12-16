import chess

VALUE = (0, 100, 320, 330, 500, 900, 0)
MATE = 100_000


def square_bonus(kind, square):
    file, rank = chess.square_file(square), chess.square_rank(square)
    center = 7 - abs(2 * file - 7) - abs(2 * rank - 7)
    if kind == chess.PAWN:
        return rank * 6 + center * 3 + (16 if file in (3, 4) and rank in (3, 4) else 0)
    if kind in (chess.KNIGHT, chess.BISHOP):
        return center * (6 if kind == chess.KNIGHT else 3) - (15 if rank == 0 else 0)
    if kind == chess.ROOK:
        return 20 if rank == 6 else 0
    if kind == chess.KING:
        return (38 if file in (1, 2, 6) and rank == 0 else 0) - 9 * rank
    return center


TABLE = {kind: [square_bonus(kind, s) for s in chess.SQUARES] for kind in chess.PIECE_TYPES}


def evaluate(board):
    score = 0
    endgame = not board.queens and chess.popcount(board.occupied) <= 12
    for side, sign in ((chess.WHITE, 1), (chess.BLACK, -1)):
        for kind in chess.PIECE_TYPES:
            for square in chess.scan_forward(board.pieces_mask(kind, side)):
                relative = square if side else chess.square_mirror(square)
                bonus = TABLE[kind][relative]
                if kind == chess.KING:
                    if endgame:
                        bonus = TABLE[chess.KNIGHT][relative]
                    else:
                        shield = chess.BB_KING_ATTACKS[square] & board.pawns & board.occupied_co[side]
                        bonus += 8 * chess.popcount(shield)
                score += sign * (VALUE[kind] + bonus)
    return score if board.turn else -score
