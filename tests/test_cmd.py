"""Tests for input setup and output handling."""

from collections.abc import Iterator
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from typer.testing import CliRunner

from wadhwani_iar_analysis.batch import Report, run_analysis
from wadhwani_iar_analysis.cmd import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def batch_directory() -> Iterator[None]:
    with TemporaryDirectory() as folder, chdir(folder):
        yield


def test_init_batch() -> None:
    result = runner.invoke(app, ["init-batch", "batch-001"])
    assert result.exit_code == 0, result.output
    for stage in ("raw", "processed"):
        batch = Path("input") / stage / "batch-001"
        assert (batch / "transcripts").is_dir()
        assert (batch / "metadata").is_dir()
    assert not Path("outputs").exists()
    assert "report" not in result.output.lower()


def test_preserves_input_files() -> None:
    export = Path("input/raw/b1/transcripts/export.txt")
    export.parent.mkdir(parents=True)
    export.write_text("original", encoding="utf-8")
    result = runner.invoke(app, ["init-batch", "b1"])
    assert result.exit_code == 0, result.output
    assert export.read_text(encoding="utf-8") == "original"


def test_keeps_report() -> None:
    report = Path("outputs/b1/report.md")
    report.parent.mkdir(parents=True)
    report.write_text("Existing results", encoding="utf-8")
    result = runner.invoke(app, ["init-batch", "b1"])
    assert result.exit_code == 0, result.output
    assert list(report.parent.iterdir()) == [report]
    assert report.read_text(encoding="utf-8") == "Existing results"


def test_rejects_paths() -> None:
    result = runner.invoke(app, ["init-batch", "../other"])
    assert result.exit_code == 2
    assert not list(Path.cwd().iterdir())


def test_analysis_uses_matching_batch_without_setup() -> None:
    source = Path("input/processed/b1/transcripts/iar_joined.csv")
    source.parent.mkdir(parents=True)
    source.write_text("recording_id\nrec01\n", encoding="utf-8")

    def summarise(path: Path) -> Report:
        assert path == source
        assert not Path("outputs").exists()
        return Report(f"Items: {len(path.read_text().splitlines()) - 1}", {"items": 1})

    first = run_analysis("b1", summarise)
    second = run_analysis("b1", lambda path: Report("Updated results", {"items": 2}))
    assert first == Path("outputs/b1/run-001/report.md")
    assert second == Path("outputs/b1/run-002/report.md")
    assert first.with_name("results.json").is_file()
    assert second.with_name("results.json").is_file()
    assert first.read_text(encoding="utf-8") == "Items: 1"
    assert second.read_text(encoding="utf-8") == "Updated results"
    assert not Path("input/raw").exists()


def test_unsuccessful_analysis_creates_no_outputs() -> None:
    def fail(path: Path) -> Report:
        raise ValueError("Invalid CSV")

    with pytest.raises(FileNotFoundError):
        run_analysis("b1", fail)
    source = Path("input/processed/b1/transcripts/iar_joined.csv")
    source.parent.mkdir(parents=True)
    source.touch()
    with pytest.raises(ValueError, match="Invalid CSV"):
        run_analysis("b1", fail)
    with pytest.raises(ValueError, match="empty report"):
        run_analysis("b1", lambda path: Report("  ", {}))
    assert not Path("outputs").exists()


def test_invalid_json_and_chart_names_publish_nothing() -> None:
    source = Path("input/processed/b1/transcripts/iar_joined.csv")
    source.parent.mkdir(parents=True)
    source.touch()
    with pytest.raises(ValueError):
        run_analysis("b1", lambda _: Report("Bad", {"score": float("nan")}))
    with pytest.raises(ValueError):
        run_analysis("b1", lambda _: Report("Bad", {}, {"../bad.svg": ""}))
    assert not Path("outputs").exists()


def test_run_skips_existing_folder_and_keeps_flat_reports() -> None:
    source = Path("input/processed/b1/transcripts/iar_joined.csv")
    source.parent.mkdir(parents=True)
    source.touch()
    output = Path("outputs/b1")
    (output / "run-001").mkdir(parents=True)
    (output / "report.md").write_text("Earlier report", encoding="utf-8")
    saved = run_analysis("b1", lambda _: Report("New report", {}))
    assert saved == output / "run-002/report.md"
    assert (output / "report.md").read_text(encoding="utf-8") == "Earlier report"
    assert not list((output / "run-001").iterdir())
