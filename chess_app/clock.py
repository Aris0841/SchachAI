"""Fischer clocks. All persisted instants and player balances are milliseconds."""
import json
import time
from collections import deque

import chess
from flask import current_app

from . import Problem


def now_ms():
    source = current_app.config.get("CLOCK_MS")
    return source() if source else time.time_ns() // 1_000_000


def create(control):
    if control is None:
        return None
    if not isinstance(control, dict):
        raise Problem("Ungültiges Zeitformat.")
    seconds, bonus = control.get("seconds"), control.get("increment", 0)
    if type(seconds) is not int or not 1 <= seconds <= 86400:
        raise Problem("Die Startzeit muss zwischen einer Sekunde und 24 Stunden liegen.")
    if type(bonus) is not int or not 0 <= bonus <= 3600:
        raise Problem("Der Zeitbonus muss zwischen 0 und 3600 Sekunden liegen.")
    return dict(seconds=seconds, increment=bonus, white=1000*seconds, black=1000*seconds,
                running="white", since=now_ms())


def snapshot(game):
    if "clock" not in game.keys() or not game["clock"]:
        return None
    clock = json.loads(game["clock"])
    side = clock["running"]
    if side:
        now = max(clock["since"], now_ms())
        clock[side] = max(0, clock[side] - (now-clock["since"]))
        clock["since"] = now
    return clock


def expired(clock):
    return clock and clock["running"] and clock[clock["running"]] == 0


def update(clock, action, next_side, finished, removed):
    if not clock:
        return None
    bonus = 1000*clock["increment"]
    if action in ("move", "ai"):
        clock[clock["running"]] += bonus
    if action == "undo":
        # Revoke increments exactly once. Thinking time already spent stays spent.
        for side in removed:
            if clock[side] <= bonus:
                raise Problem("Zeitbonus kann nicht mehr zurückgenommen werden.", 422)
            clock[side] -= bonus
    clock["running"] = None if finished else next_side
    return json.dumps(clock)


def mating_possible(board, side):
    """Prove dead material, forced endings and closed, king-only manoeuvres.

    A nonterminal branch with free piece play is treated as potentially mating.
    Never equate a theoretical draw against best defence with impossibility.
    """
    pending = deque([board.copy()])
    seen = {}
    while pending:
        b = pending.popleft()
        if b.has_insufficient_material(side):
            continue
        if b.is_checkmate():
            if b.turn != side:
                return True
            continue
        if b.is_game_over():
            continue
        key = b.fen().rsplit(" ", 2)[0]
        if seen.get(key, 150) <= b.halfmove_clock:
            continue
        seen[key] = b.halfmove_clock
        moves = list(b.legal_moves)
        if len(moves) > 1 and b.halfmove_clock < 148:
            if any(b.piece_type_at(m.from_square) != chess.KING or b.is_capture(m) for m in moves):
                # Even in a branching position every legal reply may remove the
                # only possible mating piece or end in a draw.
                for move in moves:
                    b.push(move)
                    possible = not b.has_insufficient_material(side) and (
                        not b.is_game_over() or (b.is_checkmate() and b.turn != side))
                    b.pop()
                    if possible:
                        return True
                continue
        for move in moves:
            child = b.copy()
            child.push(move)
            pending.append(child)
    return False


def flag_result(board):
    other = not board.turn
    if not mating_possible(board, other):
        return "1/2-1/2", "Zeitüberschreitung · kein Matt möglich"
    return ("1-0" if other else "0-1"), "Zeitüberschreitung"


def budget(seconds, clock, difficulty=None):
    if difficulty:
        seconds *= (0, .6, 1., 1.15, 1.45, 1.9)[difficulty]
    if not clock:
        return seconds
    remaining = clock[clock["running"]] / 1000
    return min(seconds, max(0., remaining-.05), remaining/18 + min(remaining/15, clock["increment"]*.4))
