import random
from time import perf_counter

import chess

from .base_engine import BaseEngine, EngineConfig
from .minimax_engine import priority
from .momo_strength import adjust


class PlayerImitationEngine(BaseEngine):
    def __init__(self, model=None):
        self.model = model

    def choose_move(self, board: chess.Board, config: EngineConfig) -> chess.Move:
        return self.decide(board, config)[0]

    def decide(self, board, config):
        # Training also imports engines.evaluation. Load candidate scoring only at inference.
        from ..training.features import INDEX, candidates
        from ..training.policy import distribution
        from ..training.style import key

        if not self.model:
            raise NotImplementedError("Für dieses Profil ist noch kein Modell trainiert.")
        if not .05 <= config.temperature <= 5:
            raise ValueError("Temperatur außerhalb des gültigen Bereichs")
        deadline = perf_counter() + config.seconds
        if board.is_game_over():
            raise ValueError("Partie beendet")
        try:
            moves, rows = candidates(board, deadline)
            weights = distribution(self.model, key(board), moves, rows, config.temperature, deadline)
            weights = adjust(board, moves, rows, weights, config.difficulty, deadline)
            index = random.Random(config.seed).choices(range(len(moves)), weights)[0]
            row = rows[index]
            # Only flag provable missed mates or an avoidable mate in one.
            blunder = row[INDEX["miss_mate"]] or (
                row[INDEX["allow_mate"]] and not all(r[INDEX["allow_mate"]] for r in rows))
            return chess.Move.from_uci(moves[index]), dict(blunder=blunder, fallback=False)
        except (TimeoutError, ArithmeticError):
            move = max(board.legal_moves, key=lambda m: priority(board, m))
            return move, dict(fallback=True, blunder=False)
