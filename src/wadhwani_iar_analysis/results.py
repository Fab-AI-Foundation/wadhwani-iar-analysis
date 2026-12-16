"""Score each group once for the report, charts and JSON export."""

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .breakdowns import (
    Breakdown,
    GroupSize,
    group_items,
    read_metadata,
)
from .comparisons import Annotator, Comparison, Item, Metric, Result, Selection
from .wcpm import fluency_results

UNITS = {
    Metric.WER: "percent",
    Metric.MER: "percent",
    Metric.TRANSCRIPT: "alpha",
    Metric.CORRECTNESS: "alpha",
    Metric.WCPM: "words_per_minute",
}
RATES = (Metric.WER, Metric.MER)


@dataclass(frozen=True)
class Score:
    """A publishable score. Coverage is specific to this measure and comparison."""

    value: float | None
    unit: str
    used: GroupSize
    total: GroupSize
    components: dict[str, float | None] = field(default_factory=dict)

    @property
    def display(self) -> str:
        if self.value is None:
            return "N/A"
        if self.unit == "percent":
            return f"{self.value:.2f}%"
        if self.unit == "alpha":
            return f"{self.value:.4f}"
        return f"{self.value:.2f}"

    def export(self) -> dict:
        data = {
            "coverage": {
                "items_used": self.used.items,
                "items_total": self.total.items,
                "children_included": self.used.children,
                "children_total": self.total.children,
            },
        }
        if self.unit == "words_per_minute":
            return {"mean": self.value, **data}
        return {"combined": self.value, "components": self.components, **data}


Scores = dict[str, Score]
Series = dict[tuple[str, ...], Scores]


def _agreement_score(
    result: Result, mode: Comparison, who: Annotator, total: GroupSize
) -> Score:
    rate = result.metric in RATES
    if mode == Comparison.INDEPENDENT:
        keys = ["a_as_reference", "b_as_reference"] if rate else []
    elif who == Annotator.BOTH:
        keys = ["a_vs_ref", "b_vs_ref"]
    else:
        keys = [f"{who.value}_vs_ref"]
    # Independent alpha is symmetric and has no directional components.
    values = result.values or [None] * len(keys)
    return Score(
        result.combined,
        UNITS[result.metric],
        GroupSize(result.count, result.children),
        total,
        dict(zip(keys, values, strict=True)) if keys else {},
    )


@dataclass
class Group:
    sections: dict[str, Scores] = field(default_factory=dict)
    matched: dict[Comparison, int] = field(default_factory=dict)
    untimed: int = 0

    def export(self) -> dict:
        data = {
            comparison: {name: score.export() for name, score in scores.items()}
            for comparison, scores in self.sections.items()
        }
        if "wcpm" in data:
            data["items_without_valid_duration"] = self.untimed
        return data


def score_group(items: list[Item], selection: Selection, *, minimum: int = 0) -> Group:
    """Only grade and region views use a child minimum and include fluency."""
    group = Group()
    total = GroupSize.of(items)
    if total.children < minimum:
        return group
    for mode in selection.modes:
        matched, results = selection.agreement(items, mode)
        group.matched[mode] = matched
        if not matched and not minimum:
            results = [Result(m, 0, [], 0, None) for m in selection.metrics]
        scores = {
            r.metric.value: _agreement_score(r, mode, selection.annotator, total)
            for r in results
            if r.children >= minimum
        }
        if scores:
            group.sections[mode.value] = scores

    if minimum and selection.sources:
        fluency = {
            name: Score(
                result.mean,
                UNITS[Metric.WCPM],
                GroupSize(result.count, result.children),
                total,
            )
            for name, result in fluency_results(items, selection.sources).items()
            if result.children >= minimum
        }
        if fluency:
            group.sections["wcpm"] = fluency
            group.untimed = sum(i.duration_seconds is None for i in items)
    return group


View = dict[tuple[str, ...], Group]


@dataclass
class Results:
    overall: Group
    tasks: View = field(default_factory=dict)
    metadata: dict[tuple[str, ...], View] = field(default_factory=dict)
    unavailable: dict[str, str] = field(default_factory=dict)

    @property
    def has_wcpm(self) -> bool:
        return any(
            "wcpm" in group.sections
            for view in self.metadata.values()
            for group in view.values()
        )

    def export(self, batch: str, size: GroupSize, minimum: int) -> dict:
        # Agreement measures are always present overall. Fluency is group-only.
        included = {key for scores in self.overall.sections.values() for key in scores}
        if self.has_wcpm:
            included.add(Metric.WCPM.value)
        data = {
            "schema_version": 2,
            "batch": batch,
            "items": size.items,
            "children": size.children,
            "min_children": minimum,
            "measures": {
                m.value: {"unit": unit} for m, unit in UNITS.items() if m in included
            },
        }
        if self.overall.sections:
            data["overall"] = self.overall.export()
        if self.tasks:
            data["by_task"] = {k: g.export() for (k,), g in self.tasks.items()}
        for dimensions, view in self.metadata.items():
            groups = data.setdefault(f"by_{dimensions[0]}", {})
            for key, group in view.items():
                entry = groups.setdefault(key[0], {})
                if len(key) == 1:
                    entry["all_tasks"] = group.export()
                else:
                    entry.setdefault("by_task", {})[key[1]] = group.export()
        if self.unavailable:
            data["unavailable"] = self.unavailable
        return data

    def add_metadata(
        self,
        path: Path,
        children: dict[str, int],
        options: list[Breakdown],
        items: list[Item],
        selection: Selection,
        minimum: int,
        *,
        explicit: bool,
    ) -> None:
        if not path.is_file():
            if not selection.metrics:
                raise ValueError("WCPM needs grade or region in metadata/children.csv.")
            if explicit:
                self.unavailable["Metadata"] = "No children.csv found for this batch."
            return

        fields = list(dict.fromkeys(option.dimensions[0] for option in options))
        try:
            labels = read_metadata(path, children, fields)
        except (OSError, ValueError, csv.Error):
            if explicit or not selection.metrics:
                raise
            self.unavailable["Metadata"] = (
                "Could not read children.csv. Check the file format and child IDs."
            )
            return
        # Sort grades/regions but keep the batch task order in every view.
        order = {task: i for i, task in enumerate(dict.fromkeys(x.task for x in items))}
        for option in options:
            dimensions = option.dimensions
            groups = group_items(items, dimensions, labels)
            view = {}
            for key in sorted(groups, key=lambda k: (k[0], order.get(k[-1], 0))):
                group = groups[key]
                scores = score_group(group, selection, minimum=minimum)
                if scores.sections:
                    view[key] = scores
            if view:
                self.metadata[dimensions] = view
            elif explicit or groups:
                name = " × ".join(dimensions).capitalize()
                self.unavailable[name] = (
                    f"No score reached the minimum of {minimum} eligible children."
                    if groups
                    else "Each field needs at least two distinct labels."
                )
