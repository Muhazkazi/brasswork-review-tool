"""Metrics for paired labels and repeated predictions in sample order."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from math import ceil
from statistics import fmean, median


@dataclass(frozen=True)
class Labels:
    tags: frozenset[str]
    needs_review: bool


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


@dataclass(frozen=True)
class Confusion:
    tp: int
    fp: int
    fn: int
    tn: int

    @property
    def precision(self):
        return ratio(self.tp, self.tp + self.fp)

    @property
    def recall(self):
        return ratio(self.tp, self.tp + self.fn)

    @property
    def f1(self):
        return ratio(2 * self.tp, 2 * self.tp + self.fp + self.fn)

    @property
    def miss_rate(self):
        return ratio(self.fn, self.tp + self.fn)


def confusion(expected, predicted) -> Confusion:
    tp = fp = fn = tn = 0
    for actual, guess in zip(expected, predicted, strict=True):
        if actual:
            tp += guess
            fn += not guess
        else:
            fp += guess
            tn += not guess
    return Confusion(tp, fp, fn, tn)


def jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


@dataclass(frozen=True)
class TagScores:
    per_tag: dict[str, Confusion]
    micro_f1: float | None
    macro_f1: float | None
    exact_match: float | None


def tag_scores(expected: Sequence[frozenset[str]], predicted: Sequence[frozenset[str]],
               vocabulary: Sequence[str]) -> TagScores:
    counts = {
        tag: confusion((tag in tags for tags in expected), (tag in tags for tags in predicted))
        for tag in vocabulary
    }
    tp = sum(c.tp for c in counts.values())
    errors = sum(c.fp + c.fn for c in counts.values())
    supported = [c.f1 for c in counts.values() if c.f1 is not None]
    exact = sum(a == b for a, b in zip(expected, predicted, strict=True))
    return TagScores(counts, ratio(2 * tp, 2 * tp + errors),
                     fmean(supported) if supported else None, ratio(exact, len(expected)))


@dataclass(frozen=True)
class Stability:
    identical_tags: float | None
    identical_review: float | None
    pairwise_jaccard: float | None


def stability(runs: Sequence[Sequence[Labels]]) -> Stability:
    same_tags = same_review = cases = pairs = 0
    sum_jaccard = 0.0
    for predictions in zip(*runs, strict=True):
        cases += 1
        same_tags += len({p.tags for p in predictions}) == 1
        same_review += len({p.needs_review for p in predictions}) == 1
        for left, right in combinations(predictions, 2):
            pairs += 1
            sum_jaccard += jaccard(left.tags, right.tags)
    return Stability(ratio(same_tags, cases), ratio(same_review, cases),
                     sum_jaccard / pairs if pairs else None)


def latency(seconds: Sequence[float]) -> dict[str, float | None]:
    """Use the nearest-rank percentile, including for a single observation."""
    ordered = sorted(seconds)
    return {
        "Mean": fmean(ordered) if ordered else None,
        "Median": median(ordered) if ordered else None,
        "P95 (nearest rank)": ordered[ceil(len(ordered) * 0.95) - 1] if ordered else None,
        "Max": ordered[-1] if ordered else None,
    }
