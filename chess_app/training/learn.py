from collections import defaultdict
from math import log
from statistics import mean

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from threadpoolctl import threadpool_limits

from .features import ERRORS, INDEX, NAMES, PHASES
from .policy import combine, predict

PROFILE = ["capture", "check", "castle", "center", "develop", "repeat", "attack",
           "escape", "mate", "promo"]
METHODS = ["random", "material", "book", "profile", "style", "hybrid"]


def rates(groups, names):
    result = {}
    for name in names:
        hits, chance, n = 0, 0., 0
        for g in groups:
            present = g["x"][:, INDEX[name]] > 0
            k = int(present.sum())
            if 0 < k < len(present):
                n += 1
                hits += int(present[g["y"]])
                chance += k/len(present)
        # Smoothed log odds relative to a uniform legal choice in the same situations.
        odds = lambda v: log((v+1)/(n-v+1))
        result[name] = dict(hits=hits, opportunities=n, rate=hits/n if n else None,
                            weight=odds(hits)-odds(chance))
    return result


def fit(train, opening, estimators=85):
    groups = [g for g in train if len(g["x"]) > 1]
    x = np.concatenate([g["x"] for g in groups])
    y = np.zeros(len(x), dtype=int)
    weights = np.zeros(len(x))
    i = 0
    for g in groups:
        n = len(g["x"])
        weights[i:i+n] = .5/(n-1)
        y[i+g["y"]] = 1
        weights[i+g["y"]] = .5
        i += n
    clf = GradientBoostingClassifier(n_estimators=estimators, learning_rate=.09,
                                     max_depth=3, min_samples_leaf=15, random_state=42)
    with threadpool_limits(limits=1):
        clf.fit(x, y, sample_weight=weights)
    trees = []
    for estimator in clf.estimators_[:, 0]:
        t = estimator.tree_
        trees.append([[int(t.feature[i]), float(t.threshold[i]), int(t.children_left[i]),
                       int(t.children_right[i])] if t.feature[i] >= 0 else
                      [-1, float(t.value[i, 0, 0]) * clf.learning_rate] for i in range(t.node_count)])
    # The constant prior offset cancels within each position's softmax.
    check = x[::max(1, len(x)//100)]
    difference = clf.decision_function(check)-[predict(trees, row.tolist()) for row in check]
    assert np.ptp(difference) < 1e-6
    model = dict(trees=trees, names=NAMES, errors=rates(train, ERRORS),
                 profile=rates(train, PROFILE), book=opening)
    return model, clf


def prepare_scores(clf, groups):
    for g in groups:
        g["logits"] = clf.decision_function(g["x"]).tolist()
        g["rows"] = g["x"].tolist()


def probabilities(model, g, method, params):
    return combine(model, g["fen"], g["moves"], g["rows"], g["logits"], method, *params)


def calibrate(model, validation, method):
    if method not in ("hybrid", "style", "profile"):
        return (1., 0.)
    trials = []
    for temp in (.65, .85, 1., 1.25, 1.5):
        for weight in ((.05, .15, .35) if method in ("hybrid", "style") else (0.,)):
            loss = mean(-log(probabilities(model, g, method, (temp, weight))[g["y"]]) for g in validation)
            trials.append((loss, temp, weight))
    return min(trials)[1:]


def metrics(model, groups, method, params):
    sections = defaultdict(list)
    for g in groups:
        p = probabilities(model, g, method, params)
        y = g["y"]
        better = sum(v > p[y] for v in p)
        tied = p.count(p[y])
        row = dict(loss=-log(p[y]), rank=better+(tied+1)/2)
        for k in (1, 3, 5):
            row[f"top{k}"] = min(1., max(0., (k-better)/tied))
        stage = PHASES[int(g["rows"][0][INDEX["phase"]])]
        for part in ("all", stage, g["side"]):
            sections[part].append(row)
    return {k: dict(n=len(v), **{field: round(mean(row[field] for row in v), 5)
                                  for field in v[0]}) for k, v in sections.items()}


def agreement(model, groups, method, params):
    actual, expected, count = defaultdict(float), defaultdict(float), defaultdict(int)
    openings = defaultdict(lambda: [defaultdict(float), defaultdict(float)])
    for g in groups:
        p = probabilities(model, g, method, params)
        y = g["y"]
        for name in ERRORS:
            flags = [bool(r[INDEX[name]]) for r in g["rows"]]
            if any(flags) and not all(flags):
                actual[name] += flags[y]
                expected[name] += sum(prob for prob, hit in zip(p, flags) if hit)
                count[name] += 1
        if g["rows"][0][INDEX["number"]] == 1:
            observed, predicted = openings[g["side"]]
            observed[g["moves"][y]] += 1
            for move, prob in zip(g["moves"], p):
                predicted[move] += prob
    return dict(errors={k: dict(n=n, actual=actual[k]/n, predicted=expected[k]/n)
                        for k, n in count.items()},
                opening_overlap={side: sum(min(v, predicted[m]) for m, v in observed.items()) /
                                 sum(observed.values()) for side, (observed, predicted) in openings.items()})


def train(groups, parts, opening, estimators=85):
    ids = [{g["id"] for g in part} for part in parts]
    assert not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])
    training, validation, test = [[g for g in groups if g["game"] in subset] for subset in ids]
    model, clf = fit(training, opening, estimators)
    prepare_scores(clf, validation + test)
    tuning = {m: calibrate(model, validation, m) for m in METHODS}
    valid = {m: metrics(model, validation, m, tuning[m]) for m in METHODS}
    # Freeze all parameters and policy selection before examining the test games.
    chosen = min(("hybrid", "style", "profile", "book", "material"),
                 key=lambda m: valid[m]["all"]["loss"])
    model.update(method=chosen, temp=tuning[chosen][0], error_weight=tuning[chosen][1])
    results = {m: metrics(model, test, m, tuning[m]) for m in METHODS}
    report = dict(split=[len(p) for p in parts], decisions=[len(training),len(validation),len(test)],
                  candidates=sum(len(g["x"]) for g in training), ids=[sorted(s) for s in ids],
                  method=chosen, params=tuning, validation=valid, test=results,
                  agreement=agreement(model, test, chosen, tuning[chosen]))
    print("Validierung / Test", chosen, valid[chosen]["all"], results[chosen]["all"], flush=True)
    return model, report
