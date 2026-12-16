"""Portable inference from numeric JSON. Only the trainer needs sklearn."""
from math import exp, log
from time import perf_counter

from .features import INDEX


def softmax(values, temperature=1.0):
    peak = max(values)
    weights = [exp(max(-60, (v-peak)/temperature)) for v in values]
    total = sum(weights)
    return [w/total for w in weights]


def predict(trees, row):
    score = 0.
    for nodes in trees:
        i = 0
        while nodes[i][0] >= 0:
            feature, threshold, left, right = nodes[i]
            i = left if row[feature] <= threshold else right
        score += nodes[i][1]
    return score


def profile_scores(profile, rows):
    scores = [0.] * len(rows)
    for name, rates in profile.items():
        col = INDEX[name]
        hits = [i for i, row in enumerate(rows) if row[col]]
        if not hits or len(hits) == len(rows):
            continue
        for i in hits:
            scores[i] += rates["weight"]
    return scores


def combine(model, fen, moves, rows, logits, method, temp, error_weight=0):
    n = len(moves)
    if method == "random":
        return [1/n]*n
    if method == "material":
        return softmax([(r[INDEX["victim"]]-r[INDEX["risk"]])/180 for r in rows])
    if method == "book":
        probabilities = [1/n]*n
    else:
        errors = profile_scores(model["errors"], rows)
        base = profile_scores(model["profile"], rows) if method in ("profile", "style") else logits
        probabilities = softmax([float(v)+error_weight*e for v, e in zip(base, errors)], temp)
    if method in ("book", "hybrid", "style"):
        counts = model["book"].get(fen, {}).get("moves", {})
        hits = [counts.get(m, 0) for m in moves]
        probabilities = [(c+4*p)/(sum(hits)+4) for p, c in zip(probabilities, hits)]
    return probabilities


def distribution(model, fen, moves, rows, temperature=1., deadline=float("inf")):
    method = model["method"]
    scores = []
    for row in rows:
        if perf_counter() >= deadline:
            raise TimeoutError
        scores.append(predict(model["trees"], row) if method == "hybrid" else 0)
    probs = combine(model, fen, moves, rows, scores, method, model["temp"], model["error_weight"])
    return softmax([log(max(p, 1e-30)) for p in probs], temperature)
