"""Structural shortage-fragility scoring.

Two scorers live here:

* ``plain_hhi`` -- the textbook Herfindahl-Hirschman concentration index
  over labeler product shares.  On the December 2026 openFDA snapshot it
  *anti-predicts* current shortage listing (AUC 0.34): shortage listing
  concentrates in high-volume sterile injectables with many labelers, so
  concentration alone points the wrong way.  We ship it as a measured
  baseline, not as advice.

* The adapted fragility index and the logistic model condition supplier
  concentration on manufacturing complexity (sterile/injectable form),
  prescription status and market scale -- the adaptation that turns the
  index around (see docs/algorithms.md for before/after on identical
  substances and labels).

The logistic model is trained from scratch (gradient descent, L2) in pure
Python so a facility can retrain it on its own regulator's lists offline.
It estimates *structural* fragility from a snapshot; it is not a forecast
of a dated shortage and every output says so.
"""
from __future__ import annotations

import math
import random

FEATURE_NAMES = ("log_labelers", "log_products", "hhi", "injectable",
                 "rx_share", "anda_share", "n_forms", "n_routes",
                 "market_age_decades")


def features(sub) -> list:
    return [
        math.log(max(1, sub.n_labelers)),
        math.log(max(1, sub.n_products)),
        sub.hhi,
        1.0 if sub.injectable else 0.0,
        sub.rx_share,
        sub.anda_share,
        float(sub.n_forms),
        float(sub.n_routes),
        (2026.0 - sub.median_marketing_year) / 10.0,
    ]


def plain_hhi(sub) -> float:
    return sub.hhi


def adapted_fragility_index(sub) -> float:
    """HHI adapted to medicine supply: concentration only counts once
    sterile-manufacturing complexity, prescription status and market
    scale are accounted for.  Coefficients are the sign/magnitude pattern
    of the fitted logistic model, rounded and frozen for auditability."""
    return (1.20 * (1.0 if sub.injectable else 0.0)
            + 1.00 * sub.rx_share
            + 0.45 * math.log(max(1, sub.n_products))
            - 0.35 * math.log(max(1.0, sub.effective_suppliers)))


def auc(scores, labels) -> float:
    """Rank AUC with tie handling (Mann-Whitney)."""
    pairs = sorted(zip(scores, labels))
    n1 = sum(labels)
    n0 = len(labels) - n1
    if n1 == 0 or n0 == 0:
        raise ValueError("AUC needs both classes present")
    ranks = [0.0] * len(pairs)
    i = 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[k] = avg
        i = j
    rank_sum_pos = sum(r for r, p in zip(ranks, pairs) if p[1] == 1)
    return (rank_sum_pos - n1 * (n1 + 1) / 2.0) / (n1 * n0)


class FragilityModel:
    """Logistic regression from scratch; standardised features, L2."""

    def __init__(self, weights=None, mean=None, scale=None):
        self.weights = weights or [0.0] * (len(FEATURE_NAMES) + 1)
        self.mean = mean or [0.0] * len(FEATURE_NAMES)
        self.scale = scale or [1.0] * len(FEATURE_NAMES)

    def _design(self, sub):
        x = features(sub)
        return [1.0] + [(x[i] - self.mean[i]) / self.scale[i]
                        for i in range(len(x))]

    def predict(self, sub) -> float:
        z = sum(w * v for w, v in zip(self.weights, self._design(sub)))
        return 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, z))))

    def fit(self, substances, labels, epochs=400, lr=0.5, l2=0.01):
        X = [features(s) for s in substances]
        n, d = len(X), len(FEATURE_NAMES)
        self.mean = [sum(row[i] for row in X) / n for i in range(d)]
        self.scale = []
        for i in range(d):
            var = sum((row[i] - self.mean[i]) ** 2 for row in X) / n
            self.scale.append(math.sqrt(var) or 1.0)
        design = [[1.0] + [(row[i] - self.mean[i]) / self.scale[i]
                            for i in range(d)] for row in X]
        w = [0.0] * (d + 1)
        for _ in range(epochs):
            grad = [0.0] * (d + 1)
            for row, y in zip(design, labels):
                z = sum(wi * vi for wi, vi in zip(w, row))
                p = 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, z))))
                err = p - y
                for i in range(d + 1):
                    grad[i] += err * row[i]
            for i in range(d + 1):
                reg = l2 * w[i] if i else 0.0
                w[i] -= lr * (grad[i] / n + reg)
        self.weights = w
        return self

    def coefficients(self) -> dict:
        return {name: round(w, 3) for name, w in
                zip(("intercept",) + FEATURE_NAMES, self.weights)}

    def to_dict(self) -> dict:
        return {"weights": self.weights, "mean": self.mean,
                "scale": self.scale}

    @classmethod
    def from_dict(cls, data):
        return cls(data["weights"], data["mean"], data["scale"])


def cross_validated_auc(substances, labels, folds=5, seed=7) -> dict:
    """Stratified-by-shuffle k-fold AUC + quintile calibration."""
    idx = list(range(len(substances)))
    random.Random(seed).shuffle(idx)
    fold_of = {idx[i]: i % folds for i in range(len(idx))}
    pred = [0.0] * len(substances)
    for f in range(folds):
        train = [i for i in idx if fold_of[i] != f]
        test = [i for i in idx if fold_of[i] == f]
        model = FragilityModel().fit([substances[i] for i in train],
                                     [labels[i] for i in train])
        for i in test:
            pred[i] = model.predict(substances[i])
    order = sorted(range(len(pred)), key=lambda i: pred[i])
    quintiles = []
    for q in range(5):
        sel = order[q * len(order) // 5:(q + 1) * len(order) // 5]
        quintiles.append({
            "mean_predicted": round(sum(pred[i] for i in sel) / len(sel), 4),
            "observed_rate": round(sum(labels[i] for i in sel) / len(sel), 4),
        })
    return {"auc": round(auc(pred, labels), 4), "quintiles": quintiles,
            "n": len(substances), "positives": int(sum(labels))}
