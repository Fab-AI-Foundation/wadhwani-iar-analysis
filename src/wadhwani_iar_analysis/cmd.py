"""Command-line interface for the Wadhwani IAR workflow."""

import csv
from typing import Annotated

import typer

from .batch import input_folders, run_analysis
from .breakdowns import Breakdown
from .comparisons import Annotator, Comparison, Metric, Transcript
from .reporting import render_report

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Run word-level inter-annotator reliability analysis."""


@app.command()
def init_batch(batch: str) -> None:
    """Create raw and processed folders for transcripts and optional metadata."""
    try:
        raw, processed = input_folders(batch)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc

    folders = [
        root / name for root in (raw, processed) for name in ("transcripts", "metadata")
    ]
    try:
        for folder in folders:
            folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        typer.echo(f"Could not prepare input folders: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    for folder in folders:
        typer.echo(folder.as_posix())


@app.command()
def run(
    batch: str,
    metric: Annotated[
        list[Metric] | None,
        typer.Option(
            "--metric",
            "-m",
            help="Run only the named measures. Repeat to select several.",
        ),
    ] = None,
    comparison: Annotated[
        Comparison,
        typer.Option(help="Compare A vs B, compare against REF, or run both."),
    ] = Comparison.BOTH,
    annotator: Annotated[
        Annotator,
        typer.Option(help="Choose A, B or both for comparisons against REF."),
    ] = Annotator.BOTH,
    wcpm_source: Annotated[
        list[Transcript] | None,
        typer.Option(
            "--wcpm-source",
            help="Select WCPM transcript sources. Repeat for several. Default is all.",
        ),
    ] = None,
    breakdown: Annotated[
        list[Breakdown] | None,
        typer.Option(
            "--breakdown",
            help=(
                "Choose a breakdown. Repeat to combine views. "
                "Default is all available views."
            ),
        ),
    ] = None,
    min_children: Annotated[
        int,
        typer.Option(min=2, help="Minimum eligible children per metadata score."),
    ] = 5,
) -> None:
    """Score input/processed/BATCH/transcripts/iar_joined.csv.

    Each run saves report.md and results.json, plus charts where applicable.
    The default run includes all agreement measures and both comparisons.
    WCPM requires a transcript, CAN and a positive, finite duration for the same item.
    Task breakdowns require at least two distinct nonblank task labels.
    Grade and region use children.csv when available.
    WCPM appears only by grade or region, including their task splits.
    See Transcript labels in README.md for A, B, CAN and REF.
    """
    if comparison == Comparison.INDEPENDENT and annotator != Annotator.BOTH:
        raise typer.BadParameter("Use both transcripts for independent comparisons.")
    if wcpm_source and metric and Metric.WCPM not in metric:
        raise typer.BadParameter("Include --metric wcpm to use --wcpm-source.")
    if (
        metric
        and set(metric) == {Metric.WCPM}
        and (comparison != Comparison.BOTH or annotator != Annotator.BOTH)
    ):
        raise typer.BadParameter(
            "For WCPM alone, select transcripts with --wcpm-source."
        )
    try:
        report = run_analysis(
            batch,
            lambda path: render_report(
                path,
                metric,
                comparison,
                annotator,
                wcpm_source,
                batch=batch,
                breakdowns=breakdown,
                min_children=min_children,
            ),
        )
    except (ValueError, OSError, csv.Error) as exc:
        typer.echo(f"Cannot score batch: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Saved {report.as_posix()}")
    typer.echo(f"Saved {report.with_name('results.json').as_posix()}")


if __name__ == "__main__":
    app()
