from abc import ABC, abstractmethod
from dataclasses import dataclass

import chess


@dataclass(frozen=True)
class EngineConfig:
    level: str = "normal"
    seconds: float = 2.0
    player_id: str | None = None
    temperature: float = 1.
    seed: int | None = None
    difficulty: int = 2


class BaseEngine(ABC):
    @abstractmethod
    def choose_move(self, board: chess.Board, config: EngineConfig) -> chess.Move:
        """Return one legal move without changing the board."""
