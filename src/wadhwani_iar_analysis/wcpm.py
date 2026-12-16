"""Estimate reading fluency independently for each transcript source."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import fmean

from .breakdowns import GroupSize
from .comparisons import Item, Transcript
from .original_code.wer_mer.metrics import score_error_rate

LABELS = {
    Transcript.A: "A",
    Transcript.B: "B",
    Transcript.REFERENCE: "REF",
}


@dataclass(frozen=True)
class Fluency:
    items_by_child: Counter[int]
    by_child: dict[int, float]

    @property
    def count(self) -> int:
        return self.items_by_child.total()

    @property
    def mean_text(self) -> str:
        return f"{fmean(self.by_child.values()):.2f}" if self.by_child else "N/A"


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
    counts: Counter[int] = Counter()
    for item in items:
        if not _eligible(item, source):
            continue
        transcript = getattr(item, source.value)
        hits[item.child] += score_error_rate(item.prompt, transcript).C
        seconds[item.child] += item.duration_seconds
        counts[item.child] += 1
    scores = {c: 60 * hits[c] / elapsed for c, elapsed in seconds.items()}
    return Fluency(counts, scores)


def fluency_results(items: list[Item], sources: list[Transcript]) -> dict[str, Fluency]:
    return {LABELS[s]: wcpm(items, s) for s in sources}


def fluency_table(
    rows: list[tuple[tuple[str, ...], str, Fluency, GroupSize]],
    dimensions: tuple[str, ...] = (),
) -> str:
    """Use the same coverage and mean columns for overall and grouped results."""
    header = [*dimensions, "Source", "Items used", "Children included", "Mean WCPM"]
    lines = [
        "| " + " | ".join(header) + " |",
        "|" + " --- |" * (len(dimensions) + 1) + " ---: |" * 3,
    ]
    for key, label, result, total in rows:
        cells = [
            *key,
            label,
            *total.used(result.count, len(result.by_child)),
            result.mean_text,
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def fluency_section(
    items: list[Item],
    sources: list[Transcript],
    total: GroupSize,
    *,
    show_children: bool = True,
) -> tuple[str, bool]:
    """Render source-specific coverage and scores, retaining a shared child index."""
    lines = ["Words correct per minute (WCPM)", ""]
    no_data = f"WCPM unavailable. Used {total.describe(0, 0)}."
    untimed = sum(i.duration_seconds is None for i in items)
    if untimed:
        noun = "item" if len(items) == 1 else "items"
        reason = (
            f"Excluded {untimed} of {len(items)} {noun} from WCPM "
            "because duration_seconds was missing or invalid."
        )
        if untimed == len(items):
            lines.append(f"{no_data} {reason}")
            return "\n".join(lines), False
        lines += [reason, ""]

    results = fluency_results(items, sources)
    if not any(result.by_child for result in results.values()):
        lines.append(f"{no_data} No timed items have CAN and a selected transcript.")
        return "\n".join(lines).rstrip(), False

    lines.append(fluency_table([((), name, r, total) for name, r in results.items()]))
    if any(r.count < len(items) - untimed for r in results.values()):
        lines += [
            "",
            "Each source requires a transcript and CAN.",
        ]

    if show_children:
        lines += ["", *_child_table(results, items)]
    return "\n".join(lines), True


def _child_table(results: dict[str, Fluency], items: list[Item]) -> list[str]:
    """Keep each child's batch number across tasks and transcript sources."""
    totals = Counter(item.child for item in items)
    children = sorted({c for result in results.values() for c in result.by_child})
    lines = [
        "<details>",
        "<summary>WCPM by child</summary>",
        "",
        "Numbers in parentheses show items used out of that child’s total.",
        "",
        "| Child | " + " | ".join(results) + " |",
        "| --- |" + " ---: |" * len(results),
    ]
    for child in children:
        values = []
        for r in results.values():
            score = f"{r.by_child[child]:.2f}" if child in r.by_child else "N/A"
            values.append(f"{score} ({r.items_by_child[child]}/{totals[child]})")
        lines.append(f"| {child} | " + " | ".join(values) + " |")
    lines += ["", "</details>"]
    return lines
