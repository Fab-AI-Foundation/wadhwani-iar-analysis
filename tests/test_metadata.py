"""CLI coverage for default and selected grade and region tables."""

import re
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from typer.testing import CliRunner

from wadhwani_iar_analysis.cmd import app

HEADER = (
    "recording_id,child_id,task_type,canonical_text,reference_text,"
    "annotator_1_id,annotator_1_text,annotator_2_id,annotator_2_text,duration_seconds"
)
ROWS = [
    "r1,001,passage,red fox,red fox,x,red fox,y,red fox,3",
    "r2,002,passage,red fox,red fox,x,red fox,y,red cat,3",
    "r3,003,passage,red fox,red fox,x,red fox,y,blue cat,3",
    "r4,1,passage,red fox,red fox,x,red fox,y,red cat,3",
]
META = "001,Lower,North\n002,Lower,\n003,,North\n1,Upper,West\nabsent,Upper,West"


def run(
    rows: list[str],
    meta: str | None,
    *args: str,
    fails: bool = False,
    columns: str = "child_id,grade,region\n",
) -> str:
    with TemporaryDirectory() as folder, chdir(folder):
        batch = Path("input/processed/b1")
        csv = batch / "transcripts/iar_joined.csv"
        csv.parent.mkdir(parents=True)
        csv.write_text("\n".join([HEADER, *rows]), encoding="utf-8")
        if meta is not None:
            children = batch / "metadata/children.csv"
            children.parent.mkdir()
            children.write_text(columns + meta, encoding="utf-8")
        result = CliRunner().invoke(app, ["run", "b1", *args])
        report = Path("outputs/b1/report.md")
        if fails:
            assert result.exit_code != 0 and not report.exists()
            return result.output
        assert result.exit_code == 0, result.output
        return report.read_text(encoding="utf-8")


def section(report: str, name: str) -> str:
    heading = rf"(?m)^## \d+\. Results by {name}\n"
    return re.split(heading, report, maxsplit=1)[1].split("\n## ", 1)[0]


def test_task_and_grade_use_the_same_combined_counts_as_overall() -> None:
    rows = [
        "r1,c1,passage,the fox,the fox,A,the red fox,B,the fox,3",
        "r2,c2,passage,the fox,the fox,A,the fox,B,the fox,3",
        "r3,c3,word,red,red,A,red,B,blue,1",
    ]
    report = run(
        rows,
        "c1,3,North\nc2,3,North\nc3,4,South",
        "--comparison",
        "independent",
        "-m",
        "wer",
        "-m",
        "mer",
        "--min-children",
        "2",
    )
    overall = report.split("## 2. Results by task")[0]
    tasks = section(report, "task")
    grade = section(report, "grade")
    for metric in ("WER", "MER"):
        # Both directions together have 4/11 overall and 2/9 in this group.
        assert f"({metric}) | 3/3 | 3/3 | 33.33% | 40.00% | 36.36%" in overall
        row = f"({metric}) | 2/2 | 2/2 | 20.00% | 25.00% | 22.22%"
        assert row in tasks and row in grade


def test_partial_coverage_preserves_leading_zeros_for_each_field() -> None:
    report = run(
        ROWS,
        META,
        "--breakdown",
        "grade",
        "--breakdown",
        "region",
        "--min-children",
        "2",
    )
    grade, region = section(report, "grade"), section(report, "region")
    assert "label coverage" not in report.lower()
    for view in (grade, region):
        assert "(WER) | 2/2 | 2/2 |" in view
        assert "at least 2 eligible children" in view
    assert "Lower" in grade and "25.00%" in grade and "30.00" in grade
    assert "North" in region and "50.00%" in region and "20.00" in region
    for private in ("West", "Upper", "WCPM by child", "| Child |", "red fox"):
        assert private not in report


def test_all_crosses_grade_and_region_with_task_and_respects_filters() -> None:
    rows = ROWS[:2] + [
        "r3,001,word,red fox,red fox,x,red fox,y,blue cat,3",
        "r4,002,word,red fox,red fox,x,red fox,y,red cat,3",
        "r5,003,passage,red fox,red fox,x,red fox,y,red fox,3",
        "r6,003,word,red fox,red fox,x,red fox,y,red fox,3",
    ]
    report = run(
        rows,
        "001,Lower,North\n002,Lower,North\n003,Upper,West",
        "--breakdown",
        "all",
        "--min-children",
        "2",
        "--comparison",
        "independent",
        "-m",
        "wer",
    )
    for field in ("grade", "region"):
        assert "50.00%" in section(report, field)
        split = section(report, f"{field} and task")
        assert "passage" in split and "25.00%" in split
        assert "word" in split and "75.00%" in split
    for unwanted in ("Against REF", "(MER)", "WCPM", "α"):
        assert unwanted not in report


def test_unmatched_children_do_not_add_a_second_grade_or_task() -> None:
    rows = [*ROWS, "r5,other,word,red fox,red fox,x,red fox,y,red fox,3"]
    meta = (
        "001,Lower,North\n002,Lower,North\n003,Lower,West\n"
        "1,Lower,West\nabsent,Upper,East"
    )
    report = run(
        rows,
        meta,
        "--breakdown",
        "grade",
        "--breakdown",
        "region",
        "--breakdown",
        "region-task",
        "--min-children",
        "2",
    )
    assert "| Grade | Each field needs at least two distinct labels. |" in report
    assert "Results by grade" not in report
    assert "Results by region\n" in report
    assert "Results by region and task" not in report


def test_threshold_counts_eligible_children_per_metric_and_source() -> None:
    # In Lower, only 001 has both transcripts and a prompt, across two items.
    rows = [
        "r1,001,passage,red fox,red fox,x,red fox,y,red cat,3",
        "r2,001,passage,red fox,red fox,x,red fox,y,red cat,3",
        "r3,002,passage,,red fox,x,red fox,y,red fox,3",
        "r4,003,passage,red fox,blue fox,x,red fox,,,3",
        "r5,004,passage,red fox,red fox,x,red fox,y,red fox,3",
    ]
    report = run(
        rows,
        "001,Lower,North\n002,Lower,North\n003,Lower,North\n004,Upper,West",
        "--breakdown",
        "grade",
        "--min-children",
        "2",
        "--comparison",
        "independent",
    )
    grade = section(report, "grade")
    assert "33.33%" in grade and "50.00%" not in grade  # WER shown, MER hidden.
    assert "| Lower | A | 3/4 | 2/3 | 40.00 |" in grade
    assert "| Lower | B |" not in grade  # Only one eligible child.
    assert "(WER) | 3/4 | 2/3 |" in grade


def test_default_threshold_suppresses_four_children_with_five_items() -> None:
    rows = [*ROWS, ROWS[0].replace("r1", "r5")]
    meta = "\n".join(
        f"{child},HiddenGrade,North" for child in ("001", "002", "003", "1")
    )
    rows.append("r6,004,passage,red fox,red fox,x,red fox,y,blue cat,3")
    report = run(rows, meta + "\n004,Upper,West", "--breakdown", "grade")
    assert "50.00%" in report and "| Grade | No score reached" in report
    assert "minimum of 5 eligible children" in report
    assert "40.00%" not in report.partition("Results by grade")[2]
    assert "HiddenGrade" not in report and "WCPM by child" not in report


def test_missing_metadata_retains_overall_results() -> None:
    report = run(ROWS, None, "--breakdown", "region")
    assert "Results by region" not in report
    assert "50.00%" in report and "WCPM by child" not in report


def test_duplicate_child_error_does_not_echo_private_identifier() -> None:
    meta = "privateID,Lower,North\nprivateID,Upper,West"
    rows = [ROWS[0].replace("001", "privateID")]
    output = run(rows, meta, "--breakdown", "grade", fails=True)
    assert "duplicate" in output.lower() and "privateID" not in output


def test_minimum_cannot_be_one() -> None:
    output = run(ROWS, META, "--breakdown", "grade", "--min-children", "1", fails=True)
    assert "2" in output


@pytest.mark.parametrize(
    ("columns", "metadata"),
    [
        ("", ""),
        ("child_id,grade,region\n", ""),
        ("child_id,grade,region\n", "001, , \n002,,\n003,, "),
        ("child_id,grade,region\n", "001,Lower,North\nmissing,Upper,West"),
        ("child_id,grade,region\n", "001,Lower,North\n002, Lower , North "),
    ],
)
def test_empty_or_single_label_fields_skip_only_metadata(
    columns: str, metadata: str
) -> None:
    report = run(
        [*ROWS, ROWS[0].replace("r1,001,passage", "r5,001,word")],
        metadata,
        "--breakdown",
        "task",
        "--breakdown",
        "grade",
        "--breakdown",
        "region",
        "--min-children",
        "2",
        columns=columns,
    )
    assert "| View | Reason |" in report
    for field in ("grade", "region"):
        assert f"| {field.title()} | Each field needs at least two" in report
        assert f"Results by {field}" not in report
    assert "## 2. Results by task" in report
    assert "(WER) | 5/5 | 4/4 |" in report


def test_region_only_column_and_task_interaction() -> None:
    rows = ROWS + [
        row.replace(f"r{i},", f"x{i},").replace("passage", "word")
        for i, row in enumerate(ROWS, 1)
    ]
    report = run(
        rows,
        "001,North\n002,North\n003,West\n1,West",
        "--breakdown",
        "grade",
        "--breakdown",
        "region-task",
        "--min-children",
        "2",
        "--metric",
        "wcpm",
        "--wcpm-source",
        "b",
        columns="child_id,region\n",
    )
    assert "| Grade | Each field needs at least two distinct labels. |" in report
    assert "Results by grade" not in report
    region = section(report, "region and task")
    for task in ("passage", "word"):
        assert f"| North | {task} | B | 2/2 | 2/2 | 30.00 |" in region
        assert f"| West | {task} | B | 2/2 | 2/2 | 10.00 |" in region
    assert "WCPM by child" not in report and "(WER)" not in report
    assert "| Child |" not in report and "Results by task" not in report


def test_metadata_is_only_joined_for_requested_dimension_and_rows() -> None:
    # Multiple items from one child count once towards the child minimum.
    rows = [*ROWS, ROWS[0].replace("r1", "r5")]
    report = run(
        rows,
        "001,3,Hidden\n002,3,Hidden\n003,4,Other\n1,4,Other",
        "--breakdown",
        "grade",
        "--min-children",
        "2",
        "--comparison",
        "reference",
        "--annotator",
        "b",
        "-m",
        "wer",
        "-m",
        "mer",
        "-m",
        "transcript-alpha",
    )
    assert "Hidden" not in report and "Region" not in report
    table = section(report, "grade")
    assert "B vs REF" in table and "A vs REF" not in table
    assert "(WER) | 3/3 | 2/2 | 16.67%" in table and "Transcript α" in table
    assert "(MER)" in table and "WCPM" not in report


def test_score_coverage_uses_only_items_in_the_group() -> None:
    rows = [
        ROWS[0],
        ROWS[1],
        ROWS[2],
        ROWS[3].replace("passage", "word"),
        "r5,001,passage,red fox,red fox,x,red fox,,,",
        "r6,003,,red fox,red fox,x,red fox,y,red fox,3",
        "r7,other,,red fox,red fox,x,red fox,y,red fox,3",
    ]
    report = run(
        rows,
        "001,Lower,North\n002,Lower,North\n003,,South\n1,Upper,West\nother,Lower,",
        "--breakdown",
        "all",
        "--min-children",
        "2",
    )
    grade = section(report, "grade and task")
    assert "| Lower | Word error rate (WER) | 3/4 | 3/3 |" in section(report, "grade")
    region = section(report, "region and task")
    assert "| North | passage | B | 2/3 | 2/2 | 30.00 |" in region
    assert "| Lower | passage | Word error rate (WER) | 2/3 | 2/2 |" in grade
    assert "| Lower | passage | B | 2/3 | 2/2 | 30.00 |" in grade
    assert "Upper" not in report and "West" not in report
    assert report.count("WCPM by child") == 3


def test_default_and_all_include_individual_and_group_scores() -> None:
    rows, metadata = [], []
    for i in range(10):
        grade = "Lower" if i < 5 else "Upper"
        region = "North" if i % 2 else "South"
        metadata.append(f"private-{i},{grade},{region}")
        for task in ("passage", "word"):
            rows.append(
                f"r{len(rows)},private-{i},{task},red fox,red fox,x,red fox,y,red fox,3"
            )
    meta = "\n".join(metadata)
    report = run(rows, meta)
    assert run(rows, meta, "--breakdown", "all") == report
    assert report.count("WCPM by child") == 3
    assert "| 1 | 40.00 (2/2) |" in report
    assert "private-" not in report
    for field in ("grade", "region", "grade and task", "region and task"):
        table = section(report, field)
        assert "(WER)" in table and "Mean WCPM" in table
        assert "| Child |" not in table
    assert "| Lower | passage | REF | 5/5 | 5/5 | 40.00 |" in report
    assert "| North | A | 10/10 | 5/5 | 40.00 |" in report


def test_child_and_grade_can_be_selected_together() -> None:
    report = run(
        ROWS,
        META,
        "--breakdown",
        "child",
        "--breakdown",
        "grade",
        "--metric",
        "wcpm",
        "--min-children",
        "2",
    )
    assert "WCPM by child" in report
    assert "| Lower | A | 2/2 | 2/2 | 40.00 |" in section(report, "grade")
    assert "Results by region" not in report
    assert "Upper" not in report and "North" not in report


def test_task_only_skips_metadata_even_if_present_and_invalid() -> None:
    rows = [*ROWS, ROWS[0].replace("r1,001,passage", "r5,001,word")]
    report = run(rows, "001,Lower,North\n001,Upper,West", "--breakdown", "task")
    assert "## 2. Results by task" in report and "Mean WCPM" in report
    assert "children.csv" not in report and "WCPM by child" not in report
