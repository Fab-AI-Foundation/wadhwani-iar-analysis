"""Match each processed batch to its reports."""

import re
from collections.abc import Callable
from itertools import count
from pathlib import Path


def input_folders(batch: str) -> tuple[Path, Path]:
    """Resolve a batch ID without creating any directories."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", batch):
        raise ValueError(
            "Start with a letter or digit and use only letters, digits, - and _."
        )
    return Path("input/raw") / batch, Path("input/processed") / batch


def run_analysis(batch: str, analyse: Callable[[Path], str]) -> Path:
    """Run a supplied analysis on the CSV and save its completed Markdown report."""
    _, processed = input_folders(batch)
    source = processed / "transcripts" / "iar_joined.csv"
    if not source.is_file():
        # Earlier batches kept the transcript CSV directly under the batch.
        legacy = processed / "iar_joined.csv"
        if not legacy.is_file():
            raise FileNotFoundError(f"Missing processed transcripts: {source}")
        source = legacy

    markdown = analyse(source)
    if not markdown or not markdown.strip():
        raise ValueError("The analysis returned an empty report.")

    output = Path("outputs") / batch
    output.mkdir(parents=True, exist_ok=True)
    for number in count(1):
        name = "report.md" if number == 1 else f"report-{number}.md"
        report = output / name
        try:
            stream = report.open("x", encoding="utf-8")
        except FileExistsError:
            continue
        with stream:
            stream.write(markdown)
        return report
