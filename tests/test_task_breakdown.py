"""CLI coverage for optional task labels and per-task scores."""

from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from typer.testing import CliRunner

from wadhwani_iar_analysis.cmd import app

HEADER = (
    "recording_id,child_id,canonical_text,reference_text,"
    "annotator_1_id,annotator_1_text,annotator_2_id,annotator_2_text"
)
ROWS = [
    "r1,c1,red fox,red fox,A,red fox,B,red fox",
    "r2,c2,red,red,A,red,B,blue",
    "r3,c3,one two three,one two three,A,one two three,B,one blue three",
]


def run(tasks: list[str] | None, *options: str) -> str:
    lines = [HEADER, *ROWS]
    if tasks is not None:
        labels = ["task_type", *tasks]
        lines = [f"{row},{task}" for row, task in zip(lines, labels, strict=True)]
    with TemporaryDirectory() as folder, chdir(folder):
        source = Path("input/processed/b1/transcripts/iar_joined.csv")
        source.parent.mkdir(parents=True)
        source.write_text("\n".join(lines), encoding="utf-8")
        result = CliRunner().invoke(app, ["run", "b1", *options])
        assert result.exit_code == 0, result.output
        return Path("outputs/b1/report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "tasks",
    [None, ["", " ", ""], ["word"] * 3, [" word ", "word", ""]],
    ids=["no-column", "blank", "one-task", "one-task-and-blank"],
)
def test_fewer_than_two_named_tasks_only_show_overall(tasks: list[str] | None) -> None:
    report = run(tasks)
    assert "Results by task" not in report
    assert "(WER) | 3/3 | 3/3 | 33.33%" in report


def test_task_scores_are_recomputed_and_unlabelled_items_stay_in_totals() -> None:
    overall, breakdown = run([" passage ", "word", " "]).split("## 2. Results by task")
    assert "(WER) | 3/3 | 3/3 | 33.33% | 33.33% | 33.33%" in overall
    assert "(WER) | 3/3 | 3/3 | 0.00% | 33.33% | 16.67%" in overall
    assert "label coverage" not in breakdown.lower()
    sections = dict(s.split("\n", 1) for s in breakdown.split("\n### ")[1:])
    assert sections.keys() == {"2.1 passage", "2.2 word"}
    assert "(WER) | 1/1 | 1/1 | 0.00% | 0.00% | 0.00%" in sections["2.1 passage"]
    assert "(WER) | 1/1 | 1/1 | 100.00% | 100.00% | 100.00%" in sections["2.2 word"]
    assert "(WER) | 1/1 | 1/1 | 0.00% | 100.00% | 50.00%" in sections["2.2 word"]
    for section in sections.values():
        rows = [s for s in section.splitlines() if s.startswith("|")]
        for metric in ("(WER)", "(MER)", "Transcript α", "Word-correctness α"):
            assert sum(metric in row for row in rows) == 2
        assert "N/A" in section  # One transcript pair per task cannot establish alpha.


def test_task_labels_are_case_sensitive_and_respect_cli_filters() -> None:
    report = run(
        ["word", "Word", " word "],
        "--comparison",
        "reference",
        "--annotator",
        "b",
        "-m",
        "wer",
    )
    assert "### 2.1 word\n" in report and "### 2.2 Word\n" in report
    assert "(WER) | 2/2 | 2/2 | 20.00%" in report
    assert "(WER) | 1/1 | 1/1 | 100.00%" in report
    assert report.count("B vs REF") == 3
    for excluded in ("A as reference", "A vs REF", "(MER)", "α"):
        assert excluded not in report


def test_nested_heading_numbers_reset_and_preserve_task_names() -> None:
    report = run(["1. word", "## passage", "1. word"], "-m", "wer")
    assert [line for line in report.splitlines() if line.startswith("##")] == [
        "## 1. Overall results",
        "### 1.1 Independent transcripts",
        "### 1.2 Against REF",
        "## 2. Results by task",
        "### 2.1 1. word",
        "#### 2.1.1 Independent transcripts",
        "#### 2.1.2 Against REF",
        r"### 2.2 \#\# passage",
        "#### 2.2.1 Independent transcripts",
        "#### 2.2.2 Against REF",
        "## 3. Interpreting scores",
    ]
