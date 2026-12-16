"""Adapt transcript pairs to the ASR word-level scorers."""

from ..original_code.wer_mer.metrics import score_error_rate, score_mistake_error_rate
from ..original_code.wer_mer.statistics import aggregate_error_rate
from ..original_code.wer_mer.text import text_normalize as normalize

__all__ = ["normalize", "rate"]


def rate(metric: str, pairs: list[tuple[str, str, str]]) -> float | None:
    """Return a pooled percentage for (prompt, reference, hypothesis) triples."""
    if metric == "wer":
        return aggregate_error_rate(score_error_rate(ref, hyp) for _, ref, hyp in pairs)
    if metric == "mer":
        return aggregate_error_rate(
            score_mistake_error_rate(prompt, ref, hyp) for prompt, ref, hyp in pairs
        )
    raise ValueError(f"Unknown error rate: {metric}")
