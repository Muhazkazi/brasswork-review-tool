import pytest

from brasswork.eval_metrics import Labels, confusion, jaccard, latency, stability, tag_scores


def test_multilabel_scores():
    expected = list(map(frozenset, ["ab", "a", ""]))
    predicted = list(map(frozenset, ["a", "ac", ""]))
    scores = tag_scores(expected, predicted, "abcd")
    assert scores.per_tag["a"].precision == scores.per_tag["a"].recall == 1
    assert scores.per_tag["b"].recall == scores.per_tag["c"].precision == 0
    assert scores.per_tag["b"].precision is None
    assert scores.per_tag["d"].f1 is None
    assert scores.micro_f1 == pytest.approx(2 / 3)
    assert scores.macro_f1 == scores.exact_match == pytest.approx(1 / 3)
    assert [jaccard(a, b) for a, b in zip(expected, predicted)] == [0.5, 0.5, 1]


def test_review_miss_rate_uses_actual_positives():
    scores = confusion([True, True, True, False, False], [True, False, False, True, False])
    assert (scores.tp, scores.fp, scores.fn, scores.tn) == (1, 1, 2, 1)
    assert scores.precision == 0.5
    assert scores.recall == pytest.approx(1 / 3)
    assert scores.f1 == 0.4
    assert scores.miss_rate == pytest.approx(2 / 3)
    assert confusion([False], [False]).miss_rate is None


def test_stability_compares_all_run_pairs_within_each_case():
    a = Labels(frozenset("a"), False)
    ab = Labels(frozenset("ab"), True)
    empty = Labels(frozenset(), True)
    scores = stability([[a, empty], [ab, empty], [ab, empty]])
    assert scores.identical_tags == scores.identical_review == 0.5
    assert scores.pairwise_jaccard == pytest.approx(5 / 6)
    assert stability([[a]]).pairwise_jaccard is None
    assert stability([[]]).identical_tags is None


def test_latency_nearest_rank_and_empty_sample():
    assert latency(range(1, 21)) == {
        "Mean": 10.5, "Median": 10.5, "P95 (nearest rank)": 19, "Max": 20,
    }
    assert all(value is None for value in latency([]).values())
