"""CLI checks for words correct per minute, with and without IAR."""

import json
from collections.abc import Iterator
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from typer.testing import CliRunner

from wadhwani_iar_analysis.cmd import app

CSV = Path("input/processed/b1/transcripts/iar_joined.csv")
METADATA = Path("input/processed/b1/metadata/children.csv")
REPORT = Path("outputs/b1/run-001/report.md")
TIMED = "recording_id,child_id,canonical_text,duration_seconds,"
PAIRED = (
    "recording_id,child_id,canonical_text,reference_text,"
    "annotator_1_id,annotator_1_text,annotator_2_id,annotator_2_text"
)
PAIR = "r1,c1,red fox,red fox,x,Red fox!,y,red dog"


@pytest.fixture(autouse=True)
def isolated_batch() -> Iterator[None]:
    with TemporaryDirectory() as folder, chdir(folder):
        CSV.parent.mkdir(parents=True)
        yield


def add_grades(size: int = 2) -> None:
    METADATA.parent.mkdir()
    rows = [f"c{i},3" for i in range(1, size + 1)]
    METADATA.write_text(
        "\n".join(["child_id,grade", *rows, "other,4"]), encoding="utf-8"
    )


def run(data: str, *options: str) -> str:
    CSV.write_text(data, encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "b1", *options])
    assert result.exit_code == 0, result.output
    return REPORT.read_text(encoding="utf-8")


def test_default_without_metadata_keeps_iar_only() -> None:
    report = run(f"{PAIRED},duration_seconds\n{PAIR},2")
    assert "(WER)" in report and "Transcript α" in report
    assert "WCPM" not in report


def test_default_without_timings_keeps_iar_only() -> None:
    add_grades()
    report = run(
        f"{PAIRED}\n{PAIR}\nr2,c2,red,red,x,red,y,red\nr3,other,red,red,x,red,y,red",
        "--min-children",
        "2",
    )
    assert "(WER)" in report and "WCPM" not in report


def test_pool_time_per_child_then_average_within_grade_and_grade_task() -> None:
    add_grades()
    data = (
        TIMED + "task_type,annotator_1_id,annotator_1_text\n"
        "r1,c1,red fox,1,passage,x,RED fox!\n"
        "r2,c1,blue sky,2,word,x,blue sea\n"
        "r3,c2,fish,4,passage,x,fish\n"
        "r4,other,tree,1,word,x,tree"
    )
    report = run(data, "--metric", "wcpm", "--wcpm-source", "a", "--min-children", "2")
    grade, tasks = report.split("### 1.2 Grade × task")
    # Grade 3 averages 3 correct words in 3 seconds and 1 in 4 seconds.
    assert "| 3 | A | 37.50 | 3/3 | 2/2 |" in grade
    assert "| 3 | passage | A | 67.50 | 2/2 | 2/2 |" in tasks
    assert "| 3 | word |" not in tasks
    assert "Results by task" not in report and "Overall results" not in report
    assert "| Child |" not in report and "(WER)" not in report


def test_selected_sources_skip_missing_values_but_include_empty_transcripts() -> None:
    add_grades(4)
    data = (
        f"{PAIRED},duration_seconds\n{PAIR},2\n"
        "r2,c2,red fox,,x,red fox,y,<empty>,2\n"
        "r3,c3,red fox,red,x,red fox,y,,4\n"
        "r4,c4,red fox,red fox,x,red fox,y,red fox,\n"
        "r5,other,red,red,x,red,y,red,1"
    )
    report = run(
        data,
        "-m",
        "wcpm",
        "--wcpm-source",
        "b",
        "--wcpm-source",
        "reference",
        "--min-children",
        "2",
    )
    assert "| 3 | B | 15.00 | 2/4 | 2/4 |" in report
    assert "| 3 | REF | 37.50 | 2/4 | 2/4 |" in report
    assert "Excluded 1 of 4 items from WCPM" in report
    assert "| 3 | A |" not in report and "(WER)" not in report


def test_corrected_transcript_only_needs_no_annotator_columns() -> None:
    add_grades()
    data = (
        TIMED + "reference_text\nr1,c1,red fox,1.5,red quick fox\n"
        "r2,c2,red,1,red\nr3,other,fish,1,fish"
    )
    report = run(data, "--metric", "wcpm", "--min-children", "2")
    assert "| 3 | REF | 70.00 | 2/2 | 2/2 |" in report


@pytest.mark.parametrize("timing", ["", ",duration_seconds"])
def test_explicit_wcpm_needs_usable_timings(timing: str) -> None:
    row = PAIR + ("," if timing else "")
    CSV.write_text(f"{PAIRED}{timing}\n{row}", encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "b1", "--metric", "wcpm"])
    assert result.exit_code != 0
    assert "duration" in result.output.lower()
    assert not REPORT.exists()


def test_unusable_durations_affect_only_fluency() -> None:
    add_grades()
    rows = [
        f"{PAIR.replace('r1', f'r{i}')},{value}"
        for i, value in enumerate(["", "0", "-1", "NaN", "inf", "oops", "2.5"])
    ]
    rows += ["r7,c2,red,red,x,red,y,red,2", "r8,other,fox,fox,x,fox,y,fox,1"]
    report = run(
        "\n".join([PAIRED + ",duration_seconds", *rows]), "--min-children", "2"
    )
    assert "(WER) | 43.75% | 9/9 | 3/3 |" in report
    assert "Excluded 6 of 8 items from WCPM" in report
    assert "| 3 | A | 39.00 | 2/8 | 2/2 |" in report
    assert "| 3 | B | 27.00 | 2/8 | 2/2 |" in report
    assert "| 3 | REF | 39.00 | 2/8 | 2/2 |" in report
    data = json.loads(REPORT.with_name("results.json").read_text(encoding="utf-8"))
    grade = data["by_grade"]["3"]["all_tasks"]
    assert grade["items_without_valid_duration"] == 6
    assert grade["independent"]["wer"]["coverage"]["items_used"] == 8
    assert grade["wcpm"]["A"]["coverage"]["items_used"] == 2
    for private in ("c1", "r1", "red fox"):
        assert private not in report


def test_untimed_task_keeps_agreement_without_fabricating_wcpm() -> None:
    add_grades()
    data = (
        f"{PAIRED},task_type,duration_seconds\n{PAIR},word,2\n"
        "r2,c2,red,red,x,red,y,red,word,2\n"
        "r3,c1,fox,fox,x,fox,y,fox,passage,\n"
        "r4,c2,fox,fox,x,fox,y,fox,passage,NaN\n"
        "r5,other,red,red,x,red,y,red,word,1"
    )
    report = run(data, "--min-children", "2")
    tasks, grade = report.split("## 3. Results by grade")
    assert "WCPM" not in tasks.split("## 1. Overall results")[1]
    assert "charts/grade-task-independent-1.svg" in grade
    data = json.loads(REPORT.with_name("results.json").read_text(encoding="utf8"))
    passage = data["by_grade"]["3"]["by_task"]["passage"]
    assert "wer" in passage["independent"] and "wcpm" not in passage
    assert "| 3 | word | A | 45.00 | 2/2 | 2/2 |" in grade
    assert "Excluded 2 of 4 items from WCPM" in grade


@pytest.mark.parametrize(
    "options",
    [
        ["-m", "wcpm"],
        ["--comparison", "reference", "--annotator", "a", "--wcpm-source", "b"],
    ],
)
def test_loaded_a_and_b_require_distinct_ids(options: list[str]) -> None:
    same_id = PAIR.replace(",y,", ",x,")
    CSV.write_text(f"{PAIRED},duration_seconds\n{same_id},2", encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "b1", *options])
    assert result.exit_code == 1 and not REPORT.exists()
    assert "A and B must be different annotators" in result.output


def test_wcpm_is_independent_of_agreement_filters() -> None:
    add_grades()
    report = run(
        f"{PAIRED},duration_seconds\n{PAIR},2\n"
        "r2,c2,fox,fox,x,fox,y,fox,2\nr3,other,fox,fox,x,fox,y,fox,2",
        "-m",
        "wer",
        "-m",
        "wcpm",
        "--comparison",
        "reference",
        "--annotator",
        "a",
        "--wcpm-source",
        "b",
        "--min-children",
        "2",
    )
    assert "A vs REF" in report and "B vs REF" not in report
    assert "| 3 | B | 30.00 | 2/2 | 2/2 |" in report
    assert "| 3 | A |" not in report and "Transcript α" not in report


@pytest.mark.parametrize("view", ["child", "child-task"])
def test_individual_breakdowns_are_not_cli_choices(view: str) -> None:
    result = CliRunner().invoke(app, ["run", "b1", "--breakdown", view])
    assert result.exit_code == 2 and not REPORT.exists()
    assert "Invalid value" in result.output


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        (["--breakdown", "task"], "--breakdown grade"),
        ([], "children.csv"),
        (["--breakdown", "grade"], "5 eligible children"),
    ],
)
def test_wcpm_alone_requires_reportable_groups(options: list[str], reason: str) -> None:
    if "grade" in options:
        add_grades()
    CSV.write_text(
        f"{PAIRED},duration_seconds\n{PAIR},2\n"
        "r2,c2,fox,fox,x,fox,y,fox,2\nr3,other,fox,fox,x,fox,y,fox,2",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["run", "b1", "-m", "wcpm", *options])
    assert result.exit_code != 0 and not REPORT.exists()
    assert reason in result.output
