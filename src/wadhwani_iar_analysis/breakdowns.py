"""Read optional batch metadata and group items without saving a joined file."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from .comparisons import Item
from .inputs import label, read_rows

COVERAGE_COLUMNS = ("Items used", "Children included")

Groups = dict[tuple[str, ...], list[Item]]
Labels = dict[str, dict[int, str]]


@dataclass(frozen=True)
class GroupSize:
    """Count items and distinct children before score-specific filtering."""

    items: int
    children: int

    @classmethod
    def of(cls, items: list[Item]) -> "GroupSize":
        return cls(len(items), len({item.child for item in items}))

    def used(self, items: int, children: int) -> tuple[str, str]:
        return f"{items}/{self.items}", f"{children}/{self.children}"

    def describe(self, items: int, children: int) -> str:
        item_count, contributors = self.used(items, children)
        noun = "child" if self.children == 1 else "children"
        unit = "item" if self.items == 1 else "items"
        return f"{item_count} {unit} from {contributors} {noun}"


class Breakdown(StrEnum):
    TASK = "task"
    GRADE = "grade"
    REGION = "region"
    GRADE_TASK = "grade-task"
    REGION_TASK = "region-task"
    ALL = "all"

    @property
    def dimensions(self) -> tuple[str, ...]:
        return tuple(self.value.split("-"))

    @property
    def uses_metadata(self) -> bool:
        return self in (self.GRADE, self.REGION, self.GRADE_TASK, self.REGION_TASK)


def requested(options: list[Breakdown] | None) -> list[Breakdown]:
    """The default run and 'all' select every available view."""
    if not options or Breakdown.ALL in options:
        return [b for b in Breakdown if b != Breakdown.ALL]
    return list(dict.fromkeys(options))


def read_metadata(path: Path, children: dict[str, int], fields: list[str]) -> Labels:
    """Index requested labels by the same batch-local numbers used for WCPM."""
    labels: Labels = {field: {} for field in fields}
    for _, data in read_rows(path, unique="child_id"):
        child = children.get(data["child_id"])
        if child is None:
            continue
        for field in fields:
            if value := label(data.get(field, "")):
                labels[field][child] = value
    return labels


def group_items(
    items: list[Item], dimensions: tuple[str, ...], labels: Labels
) -> Groups:
    """Group items with all required labels if each field has at least two values."""
    groups: Groups = {}
    for item in items:
        key = tuple(
            item.task if field == "task" else labels[field].get(item.child, "")
            for field in dimensions
        )
        if all(key):
            groups.setdefault(key, []).append(item)
    # A child has one value per metadata field, so variation needs two children.
    if any(len({k[i] for k in groups}) < 2 for i in range(len(dimensions))):
        return {}
    return groups
