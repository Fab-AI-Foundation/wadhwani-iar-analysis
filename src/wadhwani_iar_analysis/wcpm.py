"""Estimate reading fluency independently for each transcript source."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import fmean

from .comparisons import Item, Transcript
from .original_code.wer_mer.metrics import score_error_rate

LABELS = {
    Transcript.A: "A",
    Transcript.B: "B",
    Transcript.REFERENCE: "REF",
}


@dataclass(frozen=True)
class Fluency:
    count: int
    children: int
    mean: float | None


def _eligible(item: Item, source: Transcript) -> bool:
    return (
        item.duration_seconds is not None
        and bool(item.prompt)
        and getattr(item, source.value) is not None
    )


def usable_sources(items: list[Item], sources: list[Transcript]) -> list[Transcript]:
    return [s for s in sources if any(_eligible(i, s) for i in items)]


def wcpm(items: list[Item], source: Transcript) -> Fluency:
    """Pool each child's correct prompt words and reading time before dividing."""
    hits: Counter[int] = Counter()
    seconds: dict[int, float] = defaultdict(float)
    count = 0
    for item in items:
        if not _eligible(item, source):
            continue
        transcript = getattr(item, source.value)
        hits[item.child] += score_error_rate(item.prompt, transcript).C
        seconds[item.child] += item.duration_seconds
        count += 1
    scores = [60 * hits[c] / elapsed for c, elapsed in seconds.items()]
    return Fluency(count, len(scores), fmean(scores) if scores else None)


def fluency_results(items: list[Item], sources: list[Transcript]) -> dict[str, Fluency]:
    return {LABELS[s]: wcpm(items, s) for s in sources}
