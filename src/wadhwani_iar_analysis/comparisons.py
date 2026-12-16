"""Read transcripts and score eligible transcript pairs."""

import math
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from .adapters.alpha import alpha
from .adapters.wer_mer import normalize, rate
from .inputs import label, read_rows


class Metric(StrEnum):
    WER = "wer"
    MER = "mer"
    TRANSCRIPT = "transcript-alpha"
    CORRECTNESS = "correctness-alpha"
    WCPM = "wcpm"


class Transcript(StrEnum):
    A = "a"
    B = "b"
    REFERENCE = "reference"


class Comparison(StrEnum):
    INDEPENDENT = "independent"
    REFERENCE = "reference"
    BOTH = "both"


class Annotator(StrEnum):
    A = "a"
    B = "b"
    BOTH = "both"


@dataclass(frozen=True)
class Item:
    """One CSV row for a recording or segment, with up to three transcripts."""

    task: str
    prompt: str
    a: str | None
    b: str | None
    reference: str | None
    child: int
    duration_seconds: float | None


def _duration(value: str) -> float | None:
    """A missing or invalid timer affects only fluency."""
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None


def _transcript(data: dict[str, str], field: str, where: str) -> str | None:
    """Recognise a confirmed empty transcript before normalising punctuation."""
    text = data.get(field, "")
    folded = text.casefold()
    if folded == "<empty>":
        return ""
    if "[empty]" in folded:
        raise ValueError(f"{where}, {field}: replace [empty] with <empty>.")
    if "<empty>" in folded:
        raise ValueError(f"{where}, {field}: use <empty> alone in the cell.")
    return normalize(text) or None


def read_items(
    path: Path,
    comparison: Comparison | None,
    annotator: Annotator,
    wcpm_sources: list[Transcript],
) -> tuple[list[Item], dict[str, int]]:
    """Read transcripts and retain the batch ID mapping for optional metadata."""
    # A single transcript can support fluency even with no transcript pair.
    slots = {1, 2} if comparison else set()
    if comparison == Comparison.REFERENCE and annotator != Annotator.BOTH:
        slots = {1} if annotator == Annotator.A else {2}
    fluency_slots = {
        i
        for i, source in enumerate((Transcript.A, Transcript.B), 1)
        if source in wcpm_sources
    }
    compare_reference = comparison in (Comparison.REFERENCE, Comparison.BOTH)
    children: dict[str, int] = {}
    items = []
    for where, data in read_rows(path, unique="recording_id"):
        timed = bool(wcpm_sources and "duration_seconds" in data)
        if not items and not timed:
            required = set()
            for i in slots:
                required.update({f"annotator_{i}_id", f"annotator_{i}_text"})
            if comparison == Comparison.REFERENCE:
                required.add("reference_text")
            if missing := required.difference(data):
                raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing)))

        duration = _duration(data["duration_seconds"]) if timed else None
        include = slots | fluency_slots if duration is not None else slots
        ids = [data.get(f"annotator_{i}_id", "") for i in (1, 2)]
        a, b = (
            _transcript(data, f"annotator_{i}_text", where) if i in include else None
            for i in (1, 2)
        )
        if (a is not None and not ids[0]) or (b is not None and not ids[1]):
            raise ValueError(f"{where}: a transcript needs an annotator ID.")
        if len(slots) == 2 and a is not None and b is not None and ids[0] == ids[1]:
            raise ValueError(f"{where}: A and B must be different annotators.")
        use_reference = compare_reference or (
            duration is not None and Transcript.REFERENCE in wcpm_sources
        )
        items.append(
            Item(
                label(data.get("task_type", "")),
                normalize(data.get("canonical_text", "")),
                a,
                b,
                _transcript(data, "reference_text", where) if use_reference else None,
                children.setdefault(data["child_id"], len(children) + 1),
                duration,
            )
        )
    if not items:
        raise ValueError("The CSV contains no items.")
    return items, children


@dataclass(frozen=True)
class Result:
    metric: Metric
    count: int
    values: list[float | None]
    children: int

    @property
    def mean(self) -> float | None:
        if not self.values or any(value is None for value in self.values):
            return None
        return sum(v for v in self.values if v is not None) / len(self.values)


def eligible(items: list[Item], mode: Comparison, who: Annotator) -> list[Item]:
    """Require the same items on both sides of a reported mean."""
    if mode == Comparison.INDEPENDENT:
        return [i for i in items if i.a is not None and i.b is not None]
    return [
        i
        for i in items
        if i.reference is not None
        and (who == Annotator.B or i.a is not None)
        and (who == Annotator.A or i.b is not None)
    ]


def score(
    items: list[Item], metric: Metric, mode: Comparison, who: Annotator
) -> Result:
    """Score one metric on a set of matched items."""
    if metric in (Metric.MER, Metric.CORRECTNESS):
        items = [i for i in items if i.prompt]
    if not items:
        return Result(metric, 0, [], 0)

    is_alpha = metric in (Metric.TRANSCRIPT, Metric.CORRECTNESS)
    if mode == Comparison.INDEPENDENT:
        directions = [("a", "b")] if is_alpha else [("a", "b"), ("b", "a")]
    else:
        slots = ("a", "b") if who == Annotator.BOTH else (who.value,)
        directions = [("reference", slot) for slot in slots]

    values = []
    for ref, other in directions:
        pairs = [(i.prompt, getattr(i, ref), getattr(i, other)) for i in items]
        if is_alpha:
            ids = (
                [(i.task, i.prompt) for i in items]
                if metric == Metric.CORRECTNESS
                else None
            )
            value = alpha(metric.value.replace("-", "_"), pairs, prompt_ids=ids)
        else:
            value = rate(metric.value, pairs)
        values.append(value)
    return Result(metric, len(items), values, len({item.child for item in items}))


@dataclass(frozen=True)
class Selection:
    """One set of scoring choices shared by the batch and every breakdown."""

    metrics: list[Metric]
    modes: list[Comparison]
    annotator: Annotator
    sources: list[Transcript]

    def agreement(
        self, items: list[Item], mode: Comparison
    ) -> tuple[int, list[Result]]:
        matched = eligible(items, mode, self.annotator)
        if not matched:
            return 0, []
        results = [score(matched, m, mode, self.annotator) for m in self.metrics]
        return len(matched), results
