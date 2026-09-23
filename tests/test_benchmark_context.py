"""Synthetic metrics have fixed-denominator recall and deterministic output."""

from scripts.benchmark_context import _ndcg, benchmark


def test_ndcg_penalizes_missing_relevant_result_at_fixed_cutoff() -> None:
    assert 0 < _ndcg(("a",), ("a", "b"), 2) < 1


def test_benchmark_is_reproducible_and_context_sizes_are_counted() -> None:
    first = benchmark()
    assert first == benchmark()
    assert first["fixture_kind"] == "synthetic_not_domain_gold"
    assert len(first["queries"]) == 4
    assert all(row["ranked_tokens"] <= 45 for row in first["queries"])
    assert all(
        row["size_ratio"] == row["ranked_tokens"] / row["full_tokens"]
        for row in first["queries"]
    )
