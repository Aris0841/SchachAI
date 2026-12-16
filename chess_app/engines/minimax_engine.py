import random
from time import perf_counter

import chess

from .base_engine import BaseEngine, EngineConfig
from .evaluation import MATE, VALUE, evaluate

DEPTH = {"easy": 1, "normal": 3, "hard": 5}


def priority(board, move):
    victim = board.piece_type_at(move.to_square) or 0
    if board.is_en_passant(move):
        victim = chess.PAWN
    capture = 10 * VALUE[victim] - VALUE[board.piece_type_at(move.from_square)] if victim else 0
    return capture + VALUE[move.promotion or 0] + 50 * board.is_castling(move)


class MinimaxEngine(BaseEngine):
    def choose_move(self, board: chess.Board, config: EngineConfig) -> chess.Move:
        deadline = perf_counter() + min(config.seconds, 2.0)
        if board.is_game_over():
            raise ValueError("Partie beendet.")
        moves = sorted(board.legal_moves, key=lambda m: priority(board, m), reverse=True)
        best = moves[0]
        try:
            for depth in range(1, DEPTH[config.level] + 1):
                alpha = -MATE
                scored = []
                for move in moves:
                    board.push(move)
                    try:
                        score = -self._search(board, depth - 1, -MATE, -alpha, deadline, 1)
                    finally:
                        board.pop()
                    scored.append((score, move))
                    alpha = max(alpha, score)
                scored.sort(key=lambda pair: pair[0], reverse=True)
                moves = [m for _, m in scored]
                best = moves[0]
                if config.level == "easy":
                    options = [m for s, m in scored if s >= alpha - 90]
                    best = random.choice(options[:8])
                if alpha >= MATE - depth:
                    break
        except TimeoutError:
            pass  # Keep the last complete iteration, or the first legal move.
        return best

    def _search(self, board, depth, alpha, beta, deadline, ply):
        if perf_counter() >= deadline:
            raise TimeoutError
        end = board.outcome()
        if end:
            return -MATE + ply if end.winner is not None else 0
        if not depth:
            return evaluate(board)
        value = -MATE
        for move in sorted(board.legal_moves, key=lambda m: priority(board, m), reverse=True):
            board.push(move)
            try:
                score = -self._search(board, depth - 1, -beta, -alpha, deadline, ply + 1)
            finally:
                board.pop()
            value = max(value, score)
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value
