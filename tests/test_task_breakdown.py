"""CLI coverage for optional task labels and per-task scores."""

import json
import re
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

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


def run(
    tasks: list[str] | None, *options: str, artifacts: dict[str, str] | None = None
) -> str:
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
        folder = Path("outputs/b1/run-001")
        if artifacts is not None:
            for path in folder.rglob("*"):
                if path.is_file():
                    artifacts[path.name] = path.read_text(encoding="utf-8")
        return (folder / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "tasks",
    [None, ["", " ", ""], ["word"] * 3, [" word ", "word", ""]],
    ids=["no-column", "blank", "one-task", "one-task-and-blank"],
)
def test_fewer_than_two_named_tasks_only_show_overall(tasks: list[str] | None) -> None:
    report = run(tasks)
    assert "Results by task" not in report
    assert "(WER) | 33.33% | 3/3 | 3/3" in report


def test_task_scores_are_recomputed_and_unlabelled_items_stay_in_totals() -> None:
    artifacts = {}
    report = run([" passage ", "word", " "], artifacts=artifacts)
    overall, breakdown = report.split("## 2. Results by task")
    assert "(WER) | 33.33% | 3/3 | 3/3" in overall
    assert "(WER) | 16.67% | 3/3 | 3/3" in overall
    data = json.loads(artifacts["results.json"])
    assert list(data["by_task"]) == ["passage", "word"]
    for comparison in ("independent", "reference"):
        filename = f"task-{comparison}-1.svg"
        assert f"charts/{filename}" in breakdown
        chart = ElementTree.fromstring(artifacts[filename])
        text = list(chart.itertext())
        assert "passage" in text and "word" in text and "N/A" in text
        for task in ("passage", "word"):
            scores = data["by_task"][task][comparison]
            assert len(scores) == 4
            assert scores["transcript-alpha"]["combined"] is None
            assert scores["wer"]["coverage"]["items_used"] == 1
            expected = (
                0 if task == "passage" else (100 if comparison == "independent" else 50)
            )
            assert scores["wer"]["combined"] == expected
            assert f"{expected:.2f}%" in text


def test_task_labels_are_case_sensitive_and_respect_cli_filters() -> None:
    artifacts = {}
    report = run(
        ["word", "Word", " word "],
        "--comparison",
        "reference",
        "--annotator",
        "b",
        "-m",
        "wer",
        artifacts=artifacts,
    )
    assert "| word | Word error rate (WER) | 20.00% | 2/2 | 2/2" in report
    assert "| Word | Word error rate (WER) | 100.00% | 1/1 | 1/1" in report
    assert "[2.1 Annotator B vs REF](#section-2-1)" in report
    assert "### 2.1 Annotator B vs REF" in report
    for excluded in ("A as reference", "A vs REF", "(MER)", "α"):
        assert excluded not in report
    data = json.loads(artifacts["results.json"])
    assert data["by_task"]["word"]["reference"]["wer"]["components"] == {"b_vs_ref": 20}


def test_nested_heading_numbers_reset_and_preserve_task_names() -> None:
    report = run(["1. word", "## passage", "1. word"], "-m", "wer")
    assert [line for line in report.splitlines() if line.startswith("##")] == [
        "## 1. Overall results",
        "### 1.1 Annotator A vs annotator B",
        "### 1.2 Annotators A and B vs REF",
        "## 2. Results by task",
        "### 2.1 Annotator A vs annotator B",
        "### 2.2 Annotators A and B vs REF",
        "## 3. Interpreting scores",
    ]
    assert "| 1. word |" in report and r"| \#\# passage |" in report


def test_contents_links_match_every_section_even_with_unusual_task_names() -> None:
    artifacts = {}
    labels = ["A [one]", "A_one", "<script>&{{results}}"]
    report = run(labels, artifacts=artifacts)
    contents, body = report.split("**Contents**\n\n", 1)[1].split("\n\n", 1)
    links = re.findall(r"\(#(section-[\d-]+)\)", contents)
    targets = re.findall(r'<a id="(section-[\d-]+)"></a>', body)
    headings = re.findall(r"^#{2,4} ([\d.]+) ", body, re.MULTILINE)
    expected = ["section-" + n.rstrip(".").replace(".", "-") for n in headings]
    assert links == targets == expected
    assert len(set(links)) == len(links) == 7
    assert "WCPM" not in contents
    assert list(json.loads(artifacts["results.json"])["by_task"]) == labels
    svg = artifacts["task-reference-1.svg"]
    assert "<script>" not in svg
    assert labels[-1] in list(ElementTree.fromstring(svg).itertext())
