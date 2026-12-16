"""Reweight a learned policy with bounded, local tactical analysis."""
import math
from time import perf_counter

import chess

from .evaluation import MATE
from .minimax_engine import MinimaxEngine


def search_scores(board, moves, depth, deadline):
    engine = MinimaxEngine()
    values = {}
    for uci in moves:
        if perf_counter() >= deadline:
            raise TimeoutError
        board.push(chess.Move.from_uci(uci))
        try:
            values[uci] = -engine._search(board, depth-1, -MATE, MATE, deadline, 1)
        finally:
            board.pop()
    return values


def adjust(board, moves, rows, weights, difficulty, deadline):
    from ..training.features import INDEX
    from ..training.policy import softmax

    if difficulty == 2:
        return weights
    if difficulty == 1:
        return softmax([math.log(p) for p in weights], 1.45)
    if difficulty not in (3, 4, 5):
        raise ValueError("Unbekannte Momo-Stufe")

    def tactical(row):
        return (row[INDEX["delta"]] - row[INDEX["risk"]] - 90*row[INDEX["ignored"]]
                - 900*row[INDEX["allow_mate"]] + 1400*row[INDEX["mate"]])

    scores = [tactical(row) for row in rows]
    if difficulty >= 4:
        # Only complete passes are compared. A timeout preserves the last
        # complete evaluation and never favours earlier move enumeration.
        try:
            two = search_scores(board, moves, 2, deadline)
            scores = [two[m] for m in moves]
            if difficulty == 5:
                best = sorted(moves, key=two.get, reverse=True)[:8]
                favourites = sorted(range(len(moves)), key=weights.__getitem__, reverse=True)[:4]
                shortlist = list(dict.fromkeys(best + [moves[i] for i in favourites]))
                three = search_scores(board, shortlist, 3, deadline)
                floor = min(three.values())
                scores = [three[m] if m in three else min(two[m], floor-80) for m in moves]
        except TimeoutError:
            pass

    # Finite penalties retain the learned preferences among comparable moves.
    peak = max(scores)
    scale = {3: 235, 4: 115, 5: 55}[difficulty]
    if board.fullmove_number <= 8:
        scale *= 1.45
    return softmax([math.log(p) - min(20., (peak-score)/scale)
                    for p, score in zip(weights, scores)])
