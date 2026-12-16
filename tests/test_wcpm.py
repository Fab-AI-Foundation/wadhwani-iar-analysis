"""CLI checks for words correct per minute, with and without IAR."""

from collections.abc import Iterator
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from typer.testing import CliRunner

from wadhwani_iar_analysis.cmd import app

CSV = Path("input/processed/b1/transcripts/iar_joined.csv")
REPORT = Path("outputs/b1/report.md")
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


def run(data: str, *options: str) -> str:
    CSV.write_text(data, encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "b1", *options])
    assert result.exit_code == 0, result.output
    return REPORT.read_text(encoding="utf-8")


def test_default_adds_all_timed_sources_to_iar() -> None:
    report = run(f"{PAIRED},duration_seconds\n{PAIR},2")
    assert "(WER)" in report and "Transcript α" in report
    assert "| A | 1/1 | 1/1 | 60.00 |" in report
    assert "| B | 1/1 | 1/1 | 30.00 |" in report
    assert "| REF | 1/1 | 1/1 | 60.00 |" in report
    assert "items used out of that child’s total" in report


def test_default_without_timings_keeps_iar_only() -> None:
    report = run(f"{PAIRED}\n{PAIR}")
    assert "(WER)" in report and "WCPM" not in report


def test_pool_time_per_child_then_average_children_and_recompute_by_task() -> None:
    data = (
        TIMED + "task_type,annotator_1_id,annotator_1_text\n"
        "r1,c1,red fox,1,passage,x,RED fox!\n"
        "r2,c1,blue sky,2,passage,x,blue sea\n"
        "r3,c2,fish,4,word,x,fish"
    )
    report = run(data, "--metric", "wcpm", "--wcpm-source", "a")
    overall, tasks = report.split("## 2. Results by task")
    # c1 reads 3 correct words in 3 seconds, c2 reads 1 in 4 seconds.
    assert "| A | 3/3 | 2/2 | 37.50 |" in overall
    assert "### 2.1 passage" in tasks and "| A | 2/2 | 1/1 | 60.00 |" in tasks
    assert "### 2.2 word" in tasks and "| A | 1/1 | 1/1 | 15.00 |" in tasks


def test_selected_sources_skip_missing_values_but_include_empty_transcripts() -> None:
    data = (
        f"{PAIRED},duration_seconds\n{PAIR},2\n"
        "r2,c2,red fox,,x,red fox,y,<empty>,2\n"
        "r3,c3,red fox,red,x,red fox,y,,4\n"
        "r4,c4,red fox,red fox,x,red fox,y,red fox,"
    )
    report = run(data, "-m", "wcpm", "--wcpm-source", "b", "--wcpm-source", "reference")
    assert "| B | 2/4 | 2/4 | 15.00 |" in report
    assert "| REF | 2/4 | 2/4 | 37.50 |" in report
    assert "| A |" not in report and "(WER)" not in report
    assert "| 2 | 0.00 (1/1) | N/A (0/1) |" in report
    assert "| 3 | N/A (0/1) | 15.00 (1/1) |" in report


def test_corrected_transcript_only_needs_no_annotator_columns() -> None:
    data = TIMED + "reference_text\nr1,c1,red fox,1.5,red quick fox"
    report = run(data, "--metric", "wcpm")
    assert "| REF | 1/1 | 1/1 | 80.00 |" in report


@pytest.mark.parametrize("timing", ["", ",duration_seconds"])
def test_explicit_wcpm_needs_usable_timings(timing: str) -> None:
    row = PAIR + ("," if timing else "")
    CSV.write_text(f"{PAIRED}{timing}\n{row}", encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "b1", "--metric", "wcpm"])
    assert result.exit_code != 0
    assert "duration" in result.output.lower()
    assert not REPORT.exists()


def test_partial_timing_reports_exclusions_without_changing_agreement() -> None:
    rows = [PAIR, PAIR.replace("r1,c1", "r2,c2"), PAIR.replace("r1,c1", "r3,c3")]
    plain = run("\n".join([PAIRED, *rows]))
    data = f"{PAIRED},duration_seconds\n{rows[0]},2\n{rows[1]},\n{rows[2]},0"
    run(data)
    timed = REPORT.with_name("report-2.md").read_text(encoding="utf-8")
    assert (
        timed.split("## 3. Words correct")[0]
        == plain.split("## 3. Interpreting scores")[0]
    )
    assert "Excluded 2 of 3 items from WCPM" in timed
    assert "| B | 1/3 | 1/3 | 30.00 |" in timed
    for private in ("c1", "r1", "red fox"):
        assert private not in timed


def test_untimed_task_keeps_agreement_without_fabricating_wcpm() -> None:
    data = (
        f"{PAIRED},task_type,duration_seconds\n{PAIR},word,2\n"
        f"{PAIR.replace('r1', 'r2')},passage,\n"
        f"{PAIR.replace('r1', 'r3')},word,NaN"
    )
    report = run(data)
    overall, tasks = report.split("## 2. Results by task")
    word, passage = tasks.split("### 2.2 passage")
    assert "Excluded 2 of 3 items from WCPM" in overall
    assert "Excluded 1 of 2 items from WCPM" in word
    assert "(WER) | 1" in passage and "WCPM unavailable" in passage
    assert "0/1 item from 0/1 child" in passage
    assert "Mean WCPM" not in passage


def test_unusable_durations_affect_only_fluency() -> None:
    rows = [
        f"{PAIR.replace('r1', f'r{i}')},{value}"
        for i, value in enumerate(["", "0", "-1", "NaN", "inf", "oops", "2.5"])
    ]
    report = run("\n".join([PAIRED + ",duration_seconds", *rows]))
    assert "(WER) | 7" in report
    assert "Excluded 6 of 7 items from WCPM" in report
    assert "| A | 1/7 | 1/1 | 48.00 |" in report


def test_wcpm_is_independent_of_agreement_filters() -> None:
    report = run(
        f"{PAIRED},duration_seconds\n{PAIR},2",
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
    )
    assert "A vs REF" in report and "B vs REF" not in report
    assert "| B | 1/1 | 1/1 | 30.00 |" in report
    assert "| A |" not in report and "Transcript α" not in report


def test_child_wcpm_pools_time_and_keeps_numbers_across_tasks() -> None:
    # The second task reverses the order in which the children appear.
    data = (
        f"{PAIRED},task_type,duration_seconds\n"
        "r1,first-id,red fox,red fox,x,red fox,y,red fox,passage,2\n"
        "r2,second-id,red fox,red fox,x,red fox,y,red cat,word,3\n"
        "r3,first-id,red,red,x,red,y,red,word,4"
    )
    report = run(data, "--wcpm-source", "reference")
    overall, tasks = report.split("## 2. Results by task")
    passage, word = tasks.split("### 2.2 word")
    for section in (overall, passage, word):
        assert section.count("| Child |") == 1
        assert "| Child | REF |" in section
        assert "(WER)" in section and "(MER)" in section and "α" in section
    assert "| 1 | 30.00 (2/2) |" in overall  # Three correct words in six seconds.
    assert "| 1 | 60.00 (1/1) |" in passage and "| 2 | 40.00 (1/1) |" not in passage
    assert "| 1 | 15.00 (1/1) |" in word and "| 2 | 40.00 (1/1) |" in word
    assert "first-id" not in report and "second-id" not in report


def test_timed_agreement_only_has_no_child_tables() -> None:
    report = run(f"{PAIRED},duration_seconds\n{PAIR},2", "-m", "wer")
    assert "(WER)" in report
    assert "| Child |" not in report and "WCPM" not in report


def test_wcpm_only_counts_items_and_distinct_children_per_task() -> None:
    report = run(
        TIMED + "task_type,annotator_1_id,annotator_1_text,reference_text\n"
        "r1,c1,red fox,2,passage,x,red fox,red fox\n"
        "r2,c1,red fox,,passage,x,red fox,red fox\n"
        "r3,c2,red fox,3,passage,x,red fox,\n"
        "r4,c1,red fox,2,word,x,red fox,red fox\n"
        "r5,c3,red fox,2,,x,red fox,red fox",
        "-m",
        "wcpm",
    )
    overall, tasks = report.split("## 2. Results by task")
    assert "| A | 4/5 | 3/3 |" in overall
    assert "| REF | 3/5 | 2/3 |" in overall
    assert "label coverage" not in tasks.lower()
    passage, word = tasks.split("### 2.2 word")
    assert "| A | 2/3 | 2/2 | 50.00 |" in passage
    assert "| REF | 1/3 | 1/2 | 60.00 |" in passage
    assert "| 1 | 60.00 (1/2) | 60.00 (1/2) |" in passage
    assert "| 2 | 40.00 (1/1) | N/A (0/1) |" in passage
    assert "| REF | 1/1 | 1/1 | 60.00 |" in word


@pytest.mark.parametrize(
    ("options", "overall_child", "task_scores", "task_child"),
    [
        ((), True, True, True),
        (("task",), False, True, False),
        (("child",), True, False, False),
        (("child-task",), False, False, True),
        (("task", "child"), True, True, False),
        (("child", "child-task"), True, False, True),
        (("task", "child-task", "child-task"), False, True, True),
    ],
)
def test_select_task_and_child_breakdowns_without_metadata(
    options: tuple[str, ...], overall_child: bool, task_scores: bool, task_child: bool
) -> None:
    rows = (
        f"{PAIRED},task_type,duration_seconds\n"
        f"{PAIR},passage,2\n"
        "r2,c1,red,red,x,red,y,red,word,4"
    )
    args = [arg for view in options for arg in ("--breakdown", view)]
    report = run(rows, *args)
    overall, heading, tasks = report.partition("## 2. Results by task")
    assert "(WER)" in overall and "| REF | 2/2 | 1/1 | 30.00 |" in overall
    assert ("| Child |" in overall) == overall_child
    assert bool(heading) == (task_scores or task_child)
    assert ("(WER)" in tasks) == task_scores
    assert tasks.count("| Child |") == (2 if task_child else 0)
    if task_child:
        assert "60.00 (1/1)" in tasks and "15.00 (1/1)" in tasks
    assert "children.csv" not in report


def test_child_task_requires_multiple_tasks() -> None:
    report = run(
        f"{PAIRED},task_type,duration_seconds\n{PAIR},word,2",
        "--breakdown",
        "child-task",
    )
    assert "Results by task" not in report and "| Child |" not in report
    assert "| REF | 1/1 | 1/1 | 60.00 |" in report
    assert "two distinct" in report


def test_child_breakdown_without_timing_preserves_agreement() -> None:
    report = run(f"{PAIRED}\n{PAIR}", "--breakdown", "child")
    assert "(WER)" in report and "| Child |" not in report
    assert "WCPM unavailable" in report


@pytest.mark.parametrize("view", ["child", "child-task"])
def test_individual_breakdowns_need_wcpm(view: str) -> None:
    CSV.write_text(f"{PAIRED},duration_seconds\n{PAIR},2", encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "b1", "-m", "wer", "--breakdown", view])
    assert result.exit_code != 0 and not REPORT.exists()
    assert "require WCPM" in result.output
