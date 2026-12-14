"""Ranking metrics over graded judgements (0, 1, 2). Unjudged jobs count as 0."""

import math


def recall_at_k(ranking: list[str], grades: dict[str, int], k: int = 10) -> float:
    """Share of all judged-relevant jobs (grade 1 or 2) that appear in the top k."""
    relevant = {key for key, grade in grades.items() if grade > 0}
    return len(relevant.intersection(ranking[:k])) / len(relevant)


def _dcg(values: list[int]) -> float:
    return sum((2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(values, start=1))


def ndcg_at_k(ranking: list[str], grades: dict[str, int], k: int = 10) -> float:
    ideal = _dcg(sorted(grades.values(), reverse=True)[:k])
    return _dcg([grades.get(key, 0) for key in ranking[:k]]) / ideal


def reciprocal_rank(ranking: list[str], grades: dict[str, int], k: int = 10) -> float:
    """1 / rank of the first relevant job in the top k, or 0 if there is none."""
    for rank, key in enumerate(ranking[:k], start=1):
        if grades.get(key, 0) > 0:
            return 1 / rank
    return 0.0
