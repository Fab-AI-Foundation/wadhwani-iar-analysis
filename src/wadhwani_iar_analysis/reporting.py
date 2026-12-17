"""Render combined scores and charts from the same groups exported to JSON."""

from pathlib import Path

from .batch import Report, input_folders
from .breakdowns import COVERAGE_COLUMNS, Breakdown, GroupSize, group_items, requested
from .charts import chart_scales, charts
from .comparisons import (
    Annotator,
    Comparison,
    Metric,
    Selection,
    Transcript,
    read_items,
)
from .results import RATES, Group, Results, Series, View, score_group
from .wcpm import usable_sources

LABEL = {
    Metric.WER: "Word error rate (WER)",
    Metric.MER: "Mistake error rate (MER)",
    Metric.TRANSCRIPT: "Transcript α",
    Metric.CORRECTNESS: "Word-correctness α (experimental)",
    Metric.WCPM: "Words correct per minute (WCPM)",
}

# Each measure links to its own formula and worked example in the handover docs.
INTERPRETATIONS = {
    Metric.WER: (
        "measure-wer-mer.md#2-word-error-rate-wer",
        "**Lower** means closer agreement on the words. "
        "For example, 10% means 10 word edits per 100 reference words.",
    ),
    Metric.MER: (
        "measure-wer-mer.md#3-mistake-error-rate-mer",
        "**Lower** means closer agreement on the child's reading mistakes. "
        "At 0%, the edit marks match even if the transcribed words differ.",
    ),
    Metric.TRANSCRIPT: (
        "measure-alpha.md#2-transcript-α",
        "**Higher** means closer agreement on what the child said, "
        "after accounting for chance.",
    ),
    Metric.CORRECTNESS: (
        "measure-alpha.md#3-word-correctness-α-experimental",
        "**Higher** means closer agreement on correct words and types of "
        "reading mistakes, after accounting for chance.",
    ),
    Metric.WCPM: (
        "measure-wcpm.md",
        "**Higher** means more prompt words read correctly per minute. "
        "Compare scores within the same task and transcript source.",
    ),
}


# Render CSV labels as plain text in Markdown tables.
LABEL_ESCAPES = str.maketrans({c: "\\" + c for c in "\\`*_[]<>#~&|"})


def _table(
    dimensions: tuple[str, ...], series: Series, comparison: str, who: Annotator
) -> str:
    fluency = comparison == "wcpm"
    single = comparison == Comparison.REFERENCE and who != Annotator.BOTH
    heading = "Score" if single else "Combined"
    header = [field.capitalize() for field in dimensions]
    header += ["Source", "Mean WCPM"] if fluency else ["Measure", heading]
    header.extend(COVERAGE_COLUMNS)
    lines = [
        "| " + " | ".join(header) + " |",
        "|" + " --- |" * (len(dimensions) + 1) + " ---: |" * 3,
    ]
    for key, scores in series.items():
        labels = [value.translate(LABEL_ESCAPES) for value in key]
        for name, score in scores.items():
            cells = [
                *labels,
                name if fluency else LABEL[name],
                score.display,
                *score.total.used(score.used.items, score.used.children),
            ]
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _score_note(metrics: list[Metric]) -> str:
    """Explain the independent score once, beside the first comparison table."""
    units = []
    if Metric.WER in metrics:
        units.append("reference words (WER)")
    if Metric.MER in metrics:
        units.append("reference edit marks (MER)")
    parts = []
    if units:
        parts.append(
            "**Combined** pools both directions, dividing total edits by total "
            + " or ".join(units)
            + "."
        )
    if any(m not in RATES for m in metrics):
        parts.append("Swapping A and B leaves α unchanged, so each α has one score.")
    return " ".join(parts)


def _title(mode: Comparison, who: Annotator) -> str:
    if mode == Comparison.INDEPENDENT:
        return "Annotator A vs annotator B"
    if who == Annotator.BOTH:
        return "Annotators A and B vs REF"
    return f"Annotator {who.value.upper()} vs REF"


def _overall_sections(
    group: Group, selection: Selection, total: GroupSize
) -> list[str]:
    sections = []
    for mode in selection.modes:
        independent = mode == Comparison.INDEPENDENT
        matched = group.matched[mode]
        scores = group.sections[mode]
        block = [_title(mode, selection.annotator)]
        if not matched:
            if independent:
                reason = "both A and B"
            elif selection.annotator == Annotator.BOTH:
                reason = "A, B and REF"
            else:
                reason = f"{selection.annotator.value.upper()} and REF"
            block.append(
                f"Unavailable. No items have {reason} ({total.describe(0, 0)})."
            )
        else:
            block.append(_table((), {(): scores}, mode, selection.annotator))
            wer = scores.get(Metric.WER)
            if wer and None in wer.components.values():
                block.append("WER is undefined with zero reference words.")
            if any(
                s.used.items and s.value is None and s.unit == "alpha"
                for s in scores.values()
            ):
                block.append(
                    "α needs at least two items with paired transcripts "
                    "and nonzero expected disagreement."
                )
            if independent:
                block.append(_score_note(selection.metrics))
            if matched < total.items:
                block.append(
                    f"Excluded {total.items - matched} of {total.items} items "
                    "with missing transcripts."
                )
            if missing := matched - min(s.used.items for s in scores.values()):
                block.append(
                    f"Items without CAN ({missing}) were excluded "
                    "from metrics that require a prompt."
                )
        sections.append("\n\n".join(block))
    return sections


def _view_sections(
    view: View,
    dimensions: tuple[str, ...],
    selection: Selection,
    assets: dict[str, str],
) -> list[str]:
    """Use a short table for a handful of scores and labelled bars for longer lists."""
    sections = []
    scales = chart_scales(view)
    for name in [*selection.modes, "wcpm"]:
        series = {
            key: group.sections[name]
            for key, group in view.items()
            if name in group.sections
        }
        if not series:
            continue
        fluency = name == "wcpm"
        title = LABEL[Metric.WCPM] if fluency else _title(name, selection.annotator)
        block = [title]
        if sum(map(len, series.values())) > 4 or (fluency and len(series) > 1):
            axis = " × ".join(dimensions).capitalize()
            description = f"{axis} · {title}"
            for index, svg in enumerate(
                charts(description, dimensions, series, scales), 1
            ):
                path = f"{'-'.join(dimensions)}-{name}-{index}.svg"
                assets[path] = svg
                block.append(f"![{description}](charts/{path})")
        else:
            block.append(_table(dimensions, series, name, selection.annotator))
        if fluency:
            untimed = sum(view[key].untimed for key in series)
            if untimed:
                total = sum(
                    next(iter(scores.values())).total.items
                    for scores in series.values()
                )
                block.append(
                    f"Excluded {untimed} of {total} items from WCPM in the groups "
                    "shown because duration_seconds was missing or invalid."
                )
        sections.append("\n\n".join(block))
    return sections


def _metadata_sections(
    results: Results, selection: Selection, minimum: int, assets: dict[str, str]
) -> list[str]:
    sections = []
    for field in ("grade", "region"):
        overall = results.metadata.get((field,), {})
        by_task = results.metadata.get((field, "task"), {})
        if not overall and not by_task:
            continue
        sections.append(f"## Results by {field}")
        sections.append(f"Each score requires at least {minimum} eligible children.")
        if overall and by_task:
            sections.append("### All tasks")
        level = "####" if by_task else "###"
        for block in _view_sections(overall, (field,), selection, assets):
            sections.append(f"{level} {block}")
        if by_task:
            sections.append(f"### {field.capitalize()} × task")
            for block in _view_sections(by_task, (field, "task"), selection, assets):
                sections.append(f"#### {block}")
    if results.unavailable:
        sections.append("## Unavailable breakdowns")
        rows = [
            f"| {name} | {reason} |" for name, reason in results.unavailable.items()
        ]
        sections.append("| View | Reason |\n| --- | --- |\n" + "\n".join(rows))
    return sections


def _interpretations(selection: Selection) -> str:
    metrics = list(selection.metrics)
    if selection.sources:
        metrics.append(Metric.WCPM)
    lines = [
        "Select a measure for its formula and a worked example.",
        "",
        "| Measure | How to read the score |",
        "| --- | --- |",
    ]
    for metric in metrics:
        guide, meaning = INTERPRETATIONS[metric]
        lines.append(f"| [{LABEL[metric]}](../../../docs/{guide}) | {meaning} |")
    return "\n".join(lines)


def _notes(selection: Selection, available: set[Comparison]) -> list[str]:
    metrics = selection.metrics
    notes = []
    rates = any(m in RATES for m in metrics)
    alphas = any(m not in RATES for m in metrics)
    paired = Comparison.REFERENCE in available and selection.annotator == Annotator.BOTH
    if rates and paired:
        notes.append("**Combined error rates** count REF once per annotator.")
    if alphas:
        notes.append(
            "**α scale.** 1 means perfect agreement. At 0, agreement matches "
            "chance. Negative values indicate less agreement than expected by chance."
        )
        if paired:
            notes.append("**Combined α.** The mean of A vs REF and B vs REF.")
    if Metric.CORRECTNESS in metrics:
        notes.append(
            "**Word-correctness α.** Different prompts can inflate this score. "
            "Pairs with different cleaned CAN values get the maximum distance of 1 "
            "when estimating expected disagreement."
        )
    if selection.sources:
        notes.append(
            "**Mean WCPM.** Each child counts equally in the mean for each source."
        )
    return notes


def _number_sections(blocks: list[str]) -> tuple[str, str]:
    """Build the contents and headings together, using numbers as unique link IDs."""
    counters: list[int] = []
    contents: list[str] = []
    numbered = []
    for i, block in enumerate(blocks):
        marker, _, text = block.partition(" ")
        if marker not in ("##", "###", "####"):
            numbered.append(block)
            continue

        depth = len(marker) - 1
        del counters[depth:]
        if len(counters) < depth:
            counters.append(0)
        counters[-1] += 1
        number = ".".join(map(str, counters))
        target = "section-" + number.replace(".", "-")
        if depth == 1:
            number += "."
        numbered.append(f'<a id="{target}"></a>\n\n{marker} {number} {text}')

        # Give each group its own row, followed by its comparison links.
        title = text.partition("\n")[0]
        is_group = (
            depth == 2 and i + 1 < len(blocks) and blocks[i + 1].startswith("#### ")
        )
        if depth > 1 and not is_group and title == "Words correct per minute (WCPM)":
            title = "WCPM"
        link = f"[{number} {title}](#{target})"
        if depth == 1:
            contents.append(f"- **{link}**")
        elif is_group:
            contents.append(f"  - {link}")
        else:
            contents[-1] += f" · {link}"

    return "\n".join(contents), "\n\n".join(numbered)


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
) -> Report:
    """Score the batch, then render the selected breakdowns where available."""
    selected = list(dict.fromkeys(metrics or Metric))
    views = requested(breakdowns)
    explicit = bool(breakdowns and Breakdown.ALL not in breakdowns)
    metadata = [view for view in views if view.uses_metadata]
    agreement = [m for m in selected if m != Metric.WCPM]
    if not agreement and not metadata:
        raise ValueError(
            "WCPM requires --breakdown grade, region, grade-task or region-task."
        )
    sources = []
    if Metric.WCPM in selected and metadata:
        sources = list(dict.fromkeys(wcpm_sources or Transcript))
    items, children = read_items(
        source, comparison if agreement else None, annotator, sources
    )
    sources = usable_sources(items, sources)
    if not agreement and not sources:
        raise ValueError(
            "No eligible transcripts for WCPM. Check duration_seconds, canonical_text "
            "and the selected transcript."
        )
    modes = (
        [Comparison.INDEPENDENT, Comparison.REFERENCE]
        if comparison == Comparison.BOTH
        else [comparison]
    )
    if not agreement:
        modes = []
    selection = Selection(agreement, modes, annotator, sources)
    results = Results(overall=score_group(items, selection))
    by_task = bool(agreement) and Breakdown.TASK in views
    if by_task:
        results.tasks = {
            key: score_group(group, selection)
            for key, group in group_items(items, ("task",), {}).items()
        }
    if metadata:
        _, processed = input_folders(batch)
        results.add_metadata(
            processed / "metadata" / "children.csv",
            children,
            metadata,
            items,
            selection,
            min_children,
            explicit=explicit,
        )

    available = {mode for mode, n in results.overall.matched.items() if n}
    if not results.has_wcpm:
        if not agreement:
            raise ValueError(
                "Check grade or region in children.csv. WCPM needs two distinct "
                f"labels per field and {min_children} eligible children per score."
            )
        if not available:
            raise ValueError(
                "No items have all the transcripts required for this comparison."
            )
        if not any(
            s.used.items
            for scores in results.overall.sections.values()
            for s in scores.values()
        ):
            raise ValueError("No items have a usable prompt. Check canonical_text.")
        selection = Selection(agreement, modes, annotator, [])

    total = GroupSize(len(items), len(children))
    assets = {}
    sections = []
    if agreement:
        overall = _overall_sections(results.overall, selection, total)
        if not results.tasks and not results.metadata:
            sections.extend(f"## {section}" for section in overall)
        else:
            sections.append("## Overall results")
            sections.extend(f"### {section}" for section in overall)
    if results.tasks:
        sections.append("## Results by task")
        for block in _view_sections(results.tasks, ("task",), selection, assets):
            sections.append(f"### {block}")
    sections.extend(_metadata_sections(results, selection, min_children, assets))
    notes = _notes(selection, available)
    if explicit and by_task and not results.tasks:
        notes.append("Task breakdowns require two distinct nonblank task labels.")
    sections.append("## Interpreting scores")
    sections.append(_interpretations(selection))
    if notes:
        sections.append("**Notes**\n\n" + "\n".join(f"- {note}" for note in notes))
    contents, body = _number_sections(sections)
    template = Path(__file__).with_name("report.md").read_text(encoding="utf-8")
    markdown = template.format(
        batch=batch,
        summary=(
            f"The batch contains {len(items)} item{'s' if len(items) != 1 else ''} "
            f"from {len(children)} {'child' if len(children) == 1 else 'children'}."
        ),
        contents=contents,
        results=body,
    )
    return Report(markdown, results.export(batch, total, min_children), assets)
