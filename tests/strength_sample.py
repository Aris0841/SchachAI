"""Optional offline check of move distributions on one position per held-out game."""
from random import Random
from statistics import mean
from time import perf_counter

import chess.engine

from chess_app import create_app
from chess_app.clock import budget
from chess_app.engines.momo_strength import adjust
from chess_app.training.corpus import ROOT, decisions, read, split
from chess_app.training.features import candidates
from chess_app.training.policy import distribution
from chess_app.training.quality import find_engine
from chess_app.training.style import key


def compare():
    registry = create_app().extensions["momo"]
    model = registry.engine(registry.active()).model
    rng = Random(67)
    results = [[] for _ in range(5)]
    with chess.engine.SimpleEngine.popen_uci(find_engine()) as sf:
        sf.configure({"Threads":1})
        for game in split(read(ROOT/"processed/games.json"))[-1]:
            positions = [b.copy() for b,_ in decisions(game)
                         if len(b.move_stack) >= 6 and b.legal_moves.count() > 4]
            if not positions:
                continue
            b = rng.choice(positions)
            moves, rows = candidates(b)
            weights = distribution(model, key(b), moves, rows)
            policies = [adjust(b,moves,rows,weights,k,perf_counter()+budget(1,None,k))
                        for k in range(1,6)]
            scores = []
            for move in moves:
                after = b.copy()
                after.push_uci(move)
                info = sf.analyse(after,chess.engine.Limit(nodes=2500),game=object())
                scores.append(info["score"].pov(b.turn))
            ranks = [1+sum(v>s for v in scores)+.5*(scores.count(s)-1) for s in scores]
            for j, probs in enumerate(policies):
                results[j].append(sum(p*r for p,r in zip(probs,ranks)))
        print(sf.id["name"], len(results[0]), [round(mean(v),3) for v in results])


if __name__ == "__main__":
    compare()
