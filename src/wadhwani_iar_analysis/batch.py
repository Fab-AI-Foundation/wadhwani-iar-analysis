"""Match each processed batch to its reports."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory


def input_folders(batch: str) -> tuple[Path, Path]:
    """Resolve a batch ID without creating any directories."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", batch):
        raise ValueError(
            "Start with a letter or digit and use only letters, digits, - and _."
        )
    return Path("input/raw") / batch, Path("input/processed") / batch


@dataclass
class Report:
    markdown: str
    results: dict
    charts: dict[str, str] = field(default_factory=dict)


def run_analysis(batch: str, analyse: Callable[[Path], Report]) -> Path:
    """Publish a complete run together, preserving previous and legacy reports."""
    _, processed = input_folders(batch)
    source = processed / "transcripts" / "iar_joined.csv"
    if not source.is_file():
        # Earlier batches kept the transcript CSV directly under the batch.
        legacy = processed / "iar_joined.csv"
        if not legacy.is_file():
            raise FileNotFoundError(f"Missing processed transcripts: {source}")
        source = legacy

    report = analyse(source)
    if not report.markdown.strip():
        raise ValueError("The analysis returned an empty report.")
    data = json.dumps(report.results, ensure_ascii=False, allow_nan=False, indent=2)
    if any(not re.fullmatch(r"[a-z0-9-]+\.svg", name) for name in report.charts):
        raise ValueError("Invalid chart filename.")

    output = Path("outputs") / batch
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output, prefix=".building-") as tmp:
        folder = Path(tmp)
        (folder / "report.md").write_text(report.markdown, encoding="utf-8")
        (folder / "results.json").write_text(data + "\n", encoding="utf-8")
        if report.charts:
            (folder / "charts").mkdir()
            for name, svg in report.charts.items():
                (folder / "charts" / name).write_text(svg, encoding="utf-8")
        for number in count(1):
            destination = output / f"run-{number:03d}"
            if destination.exists():
                continue
            try:
                folder.rename(destination)
            except OSError:
                if destination.exists():
                    continue
                raise
            return destination / "report.md"
