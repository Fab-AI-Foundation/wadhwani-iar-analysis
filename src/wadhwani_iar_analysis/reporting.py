"""Render aggregate results without exporting transcripts or annotator IDs."""

import csv
from pathlib import Path

from .batch import input_folders
from .breakdowns import (
    Breakdown,
    Groups,
    GroupSize,
    group_items,
    read_metadata,
    requested,
)
from .comparisons import (
    Annotator,
    Comparison,
    Item,
    Metric,
    Result,
    Selection,
    Transcript,
    read_items,
)
from .wcpm import fluency_results, fluency_section, fluency_table, usable_sources

LABEL = {
    Metric.WER: "Word error rate (WER)",
    Metric.MER: "Mistake error rate (MER)",
    Metric.TRANSCRIPT: "Transcript α",
    Metric.CORRECTNESS: "Word-correctness α (experimental)",
}


RATES = (Metric.WER, Metric.MER)
# Render CSV labels as plain text in Markdown headings.
LABEL_ESCAPES = str.maketrans({c: "\\" + c for c in "\\`*_[]<>#~&|"})


def _table(
    rows: list[tuple[tuple[str, ...], Result, GroupSize]],
    independent: bool,
    who: Annotator,
    dimensions: tuple[str, ...] = (),
) -> str:
    """Keep symmetric alpha separate from the two error-rate directions."""
    header = [*dimensions, "Measure", "Items used", "Children included"]
    components = who == Annotator.BOTH
    if independent:
        components = any(r.metric in RATES for _, r, _ in rows)
        if components:
            header += ["A as reference", "B as reference"]
        header.append("A vs B")
    elif who == Annotator.BOTH:
        header += ["A vs REF", "B vs REF", "Combined"]
    else:
        header.append(f"{who.value.upper()} vs REF")

    lines = [
        "| " + " | ".join(header) + " |",
        "|"
        + " --- |" * (len(dimensions) + 1)
        + " ---: |" * (len(header) - len(dimensions) - 1),
    ]
    for key, result, total in rows:
        rate = result.metric in RATES

        def show(value: float | None) -> str:
            if value is None:
                return "N/A"
            return f"{value:.2f}%" if rate else f"{value:.4f}"

        cells = [*key, LABEL[result.metric], *total.used(result.count, result.children)]
        if components:
            if independent and not rate:
                cells.extend(["—", "—"])
            else:
                cells.extend([show(v) for v in result.values] or ["N/A", "N/A"])
        cells.append(show(result.combined))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _title(mode: Comparison) -> str:
    if mode == Comparison.INDEPENDENT:
        return "Independent transcripts"
    return "Against REF"


def _section(
    results: list[Result], mode: Comparison, who: Annotator, total: GroupSize
) -> str:
    independent = mode == Comparison.INDEPENDENT
    block = [_title(mode)]
    if not results:
        reason = "both A and B" if independent else "REF and the selected transcripts"
        block.append(f"Unavailable. No items have {reason} ({total.describe(0, 0)}).")
    else:
        block.append(_table([((), r, total) for r in results], independent, who))
        if any(r.metric == Metric.WER and None in r.values for r in results):
            block.append("WER is undefined for a direction with zero reference words.")
        if any(
            r.count and r.combined is None and r.metric not in RATES for r in results
        ):
            block.append(
                "α needs at least two items with paired transcripts "
                "and nonzero expected disagreement."
            )
    return "\n\n".join(block)


def _score_group(
    items: list[Item],
    selection: Selection,
    *,
    by_task: bool = False,
    show_child_wcpm: bool,
) -> tuple[list[str], set[Comparison]]:
    """Apply the same matching, pooling and averaging rules at both levels."""
    sections = []
    total = GroupSize.of(items)
    available = set()
    has_items = False
    for mode in selection.modes:
        matched, results = selection.agreement(items, mode)
        if matched:
            available.add(mode)
            has_items |= any(r.count > 0 for r in results)
        section = _section(results, mode, selection.annotator, total)
        if matched and matched < len(items):
            section += (
                f"\n\nExcluded {len(items) - matched} of {len(items)} items "
                "with missing transcripts."
            )
        if results and (missing := matched - min(r.count for r in results)):
            section += (
                f"\n\nItems without CAN ({missing}) were excluded "
                "from metrics that require a prompt."
            )
        sections.append(section)

    # Fluency is independent of agreement. It needs no transcript pair.
    if selection.sources:
        fluency, scored = fluency_section(
            items, selection.sources, total, show_children=show_child_wcpm
        )
        sections.append(fluency)
        if scored or by_task or has_items:
            return sections, available
        raise ValueError(
            "No eligible transcripts for WCPM. Check duration_seconds, canonical_text "
            "and the selected transcript."
        )

    # Missing pairs or prompts in one task must not block the other results.
    if not by_task and not available:
        raise ValueError(
            "No items have all the transcripts required for this comparison."
        )
    if not by_task and not has_items:
        raise ValueError("No items have a usable prompt. Check canonical_text.")
    return sections, available


def _breakdown_tables(
    groups: Groups,
    dimensions: tuple[str, ...],
    selection: Selection,
    minimum: int,
) -> list[str]:
    """Check distinct contributors after each metric's own eligibility filters."""
    headers = tuple(field.capitalize() for field in dimensions)
    rows = {mode: [] for mode in selection.modes}
    fluency = []
    for key, group in sorted(groups.items()):
        total = GroupSize.of(group)
        if total.children < minimum:
            continue
        cells = tuple(value.translate(LABEL_ESCAPES) for value in key)
        for mode in selection.modes:
            _, results = selection.agreement(group, mode)
            rows[mode].extend(
                (cells, r, total) for r in results if r.children >= minimum
            )
        for name, result in fluency_results(group, selection.sources).items():
            if len(result.by_child) >= minimum:
                fluency.append((cells, name, result, total))

    sections = []
    for mode, scores in rows.items():
        if scores:
            sections.append(f"### {_title(mode)}")
            sections.append(
                _table(
                    scores, mode == Comparison.INDEPENDENT, selection.annotator, headers
                )
            )
    if fluency:
        sections += [
            "### Words correct per minute (WCPM)",
            fluency_table(fluency, headers),
        ]
    return sections


def _metadata_sections(
    path: Path,
    children: dict[str, int],
    options: list[Breakdown],
    items: list[Item],
    selection: Selection,
    minimum: int,
    *,
    explicit: bool,
) -> list[str]:
    if not path.is_file():
        if not explicit:
            return []
        return [
            "## Unavailable breakdowns",
            "No children.csv found for this batch. Metadata breakdowns skipped.",
        ]

    fields = list(dict.fromkeys(option.dimensions[0] for option in options))
    try:
        labels = read_metadata(path, children, fields)
    except (OSError, ValueError, csv.Error):
        if explicit:
            raise
        return [
            "## Unavailable breakdowns",
            "Could not read children.csv. Check the file format and child IDs.",
        ]
    sections = []
    skipped = []
    for option in options:
        dimensions = option.dimensions
        groups = group_items(items, dimensions, labels)
        tables = _breakdown_tables(groups, dimensions, selection, minimum)
        if tables:
            sections.append("## Results by " + " and ".join(dimensions))
            sections.append(
                f"Each score requires at least {minimum} eligible children."
            )
            sections.extend(tables)
        elif explicit or groups:
            name = " × ".join(dimensions).capitalize()
            reason = (
                f"No score reached the minimum of {minimum} eligible children."
                if groups
                else "Each field needs at least two distinct labels."
            )
            skipped.append(f"| {name} | {reason} |")
    if skipped:
        sections.append("## Unavailable breakdowns")
        sections.append("| View | Reason |\n| --- | --- |\n" + "\n".join(skipped))
    return sections


def _notes(selection: Selection, available: set[Comparison]) -> list[str]:
    metrics = selection.metrics
    notes = []
    rates = any(m in RATES for m in metrics)
    alphas = any(m not in RATES for m in metrics)
    independent = Comparison.INDEPENDENT in available
    paired = Comparison.REFERENCE in available and selection.annotator == Annotator.BOTH
    if rates:
        notes.append("Lower error rates mean closer agreement.")
        if independent:
            notes.append(
                "A vs B divides total edits by total reference words or edit marks "
                "across both directions."
            )
        if paired:
            notes.append(
                "Against REF, combined error rates count REF once per annotator."
            )
    if alphas:
        notes.append("Higher α means closer agreement.")
        if independent:
            notes.append("Each independent α is a single, symmetric score.")
        if paired:
            notes.append("Combined α is the mean of A vs REF and B vs REF.")
    if Metric.CORRECTNESS in metrics:
        notes.append(
            "Word-correctness α is experimental. Pairs with different CAN values "
            "after text cleaning get distance 1, which can inflate the score."
        )
    return notes


def _number_sections(blocks: list[str]) -> tuple[str, int]:
    """Number the selected headings and return the next section number for notes."""
    section = subsection = detail = 0
    numbered = []
    for block in blocks:
        if block.startswith("## "):
            section += 1
            subsection = 0
            block = f"## {section}. {block[3:]}"
        elif block.startswith("### "):
            subsection += 1
            detail = 0
            block = f"### {section}.{subsection} {block[4:]}"
        elif block.startswith("#### "):
            detail += 1
            block = f"#### {section}.{subsection}.{detail} {block[5:]}"
        numbered.append(block)
    return "\n\n".join(numbered), section + 1


def render_report(
    source: Path,
    metrics: list[Metric] | None,
    comparison: Comparison,
    annotator: Annotator,
    wcpm_sources: list[Transcript] | None = None,
    *,
    batch: str,
    breakdowns: list[Breakdown] | None = None,
    min_children: int = 5,
) -> str:
    """Score the batch, then render the selected breakdowns where available."""
    selected = list(dict.fromkeys(metrics or Metric))
    views = requested(breakdowns)
    explicit = bool(breakdowns and Breakdown.ALL not in breakdowns)
    child_requested = explicit and (
        Breakdown.CHILD in views or Breakdown.CHILD_TASK in views
    )
    if child_requested and Metric.WCPM not in selected:
        raise ValueError("Child breakdowns require WCPM. Include --metric wcpm.")
    agreement = [m for m in selected if m != Metric.WCPM]
    sources = []
    if Metric.WCPM in selected:
        sources = list(dict.fromkeys(wcpm_sources or Transcript))
    items, children = read_items(
        source, comparison if agreement else None, annotator, sources
    )
    if sources and not wcpm_sources:
        usable = usable_sources(items, sources)
        # An explicit request gets a diagnostic even when every duration is absent.
        if usable or (not metrics and not child_requested):
            sources = usable
    modes = (
        [Comparison.INDEPENDENT, Comparison.REFERENCE]
        if comparison == Comparison.BOTH
        else [comparison]
    )
    if not agreement:
        modes = []
    selection = Selection(agreement, modes, annotator, sources)
    show_child = bool(sources) and Breakdown.CHILD in views
    show_child_task = bool(sources) and Breakdown.CHILD_TASK in views
    overall, available = _score_group(items, selection, show_child_wcpm=show_child)
    by_task = Breakdown.TASK in views
    groups = group_items(items, ("task",), {}) if by_task or show_child_task else {}
    if not groups:
        sections = [f"## {section}" for section in overall]
    else:
        sections = ["## Overall results"]
        sections.extend(f"### {section}" for section in overall)
        sections.append("## Results by task")
        # Child × task alone needs only the fluency results for that task.
        task_selection = selection if by_task else Selection([], [], annotator, sources)
        for (task,), group in groups.items():
            sections.append(f"### {task.translate(LABEL_ESCAPES)}")
            breakdown, _ = _score_group(
                group,
                task_selection,
                by_task=True,
                show_child_wcpm=show_child_task,
            )
            sections.extend(f"#### {section}" for section in breakdown)

    metadata = [view for view in views if view.uses_metadata]
    if metadata:
        _, processed = input_folders(batch)
        sections += _metadata_sections(
            processed / "metadata" / "children.csv",
            children,
            metadata,
            items,
            selection,
            min_children,
            explicit=explicit,
        )

    notes = _notes(selection, available)
    if explicit and (by_task or show_child_task) and not groups:
        notes.append("Task breakdowns require two distinct nonblank task labels.")
    if sources:
        notes.append(
            "WCPM counts words matching CAN per minute of timed reading. "
            "Each child counts equally in the mean for each transcript source."
        )
        if show_child or (show_child_task and groups):
            notes.append(
                "Child numbers follow first appearance in the batch "
                "and stay the same across tasks."
            )
    results, notes_number = _number_sections(sections)
    template = Path(__file__).with_name("report.md").read_text(encoding="utf-8")
    return (
        template.replace("{{batch}}", batch)
        .replace(
            "{{summary}}",
            f"The batch contains {len(items)} item{'s' if len(items) != 1 else ''} "
            f"from {len(children)} {'child' if len(children) == 1 else 'children'}.",
        )
        .replace("{{notes}}", "\n".join(f"- {note}" for note in notes))
        .replace("{{notes_number}}", str(notes_number))
        .replace("{{results}}", results)
    )
