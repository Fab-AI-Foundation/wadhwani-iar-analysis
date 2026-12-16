"""Adapt transcript pairs to the ASR word-level scorers."""

from collections.abc import Iterable

from ..original_code.wer_mer.metrics import (
    Counts,
    score_error_rate,
    score_mistake_error_rate,
)
from ..original_code.wer_mer.statistics import aggregate_error_rate
from ..original_code.wer_mer.text import text_normalize as normalize

__all__ = ["normalize", "pooled_rates", "rate"]

Pairs = Iterable[tuple[str, str, str]]


def _totals(metric: str, pairs: Pairs) -> Counts:
    """Keep raw counts for one direction, including edits when N is zero."""
    if metric not in {"wer", "mer"}:
        raise ValueError(f"Unknown error rate: {metric}")
    total = Counts(S=0, D=0, I=0, C=0, N=0)
    for prompt, ref, hyp in pairs:
        row = (
            score_error_rate(ref, hyp)
            if metric == "wer"
            else score_mistake_error_rate(prompt, ref, hyp)
        )
        total.S += row.S
        total.D += row.D
        total.I += row.I
        total.C += row.C
        total.N += row.N
    return total


def pooled_rates(
    metric: str, directions: Iterable[Pairs]
) -> tuple[list[float | None], float | None]:
    """Score each direction and their combined counts with one alignment per pair."""
    totals = [_totals(metric, pairs) for pairs in directions]
    values = [aggregate_error_rate([row]) for row in totals]
    return values, aggregate_error_rate(totals)


def rate(metric: str, pairs: Pairs) -> float | None:
    """Return a pooled percentage for (prompt, reference, hypothesis) triples."""
    return aggregate_error_rate([_totals(metric, pairs)])
