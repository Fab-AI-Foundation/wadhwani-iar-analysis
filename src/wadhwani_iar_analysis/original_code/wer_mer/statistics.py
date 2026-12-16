"""Pooled error rate for one comparison direction."""

from collections.abc import Iterable

from .metrics import Counts


def aggregate_error_rate(counts: Iterable[Counts]) -> float | None:
    """Pool counts before dividing. A zero total denominator is undefined."""
    errors = units = 0
    for row in counts:
        errors += row.S + row.D + row.I
        units += row.N
    return 100.0 * errors / units if units else None
