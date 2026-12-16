"""CLI coverage for default and selected grade and region tables."""

import json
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
    artifacts: dict[str, str] | None = None,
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
        report = Path("outputs/b1/run-001/report.md")
        if fails:
            assert result.exit_code != 0 and not report.exists()
            return result.output
        assert result.exit_code == 0, result.output
        if artifacts is not None:
            for path in report.parent.rglob("*"):
                if path.is_file():
                    artifacts[path.name] = path.read_text(encoding="utf-8")
        return report.read_text(encoding="utf-8")


def section(report: str, name: str, *, by_task: bool = False) -> str:
    heading = rf"(?m)^## \d+\. Results by {name}\n"
    parent = re.split(heading, report, maxsplit=1)[1].split("\n## ", 1)[0]
    split = rf"(?m)^### \d+\.\d+ {name.capitalize()} × task\n"
    parts = re.split(split, parent, maxsplit=1)
    return parts[1] if by_task else parts[0]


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
        assert f"({metric}) | 36.36% | 3/3 | 3/3" in overall
        row = f"({metric}) | 22.22% | 2/2 | 2/2"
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
    for view, score in ((grade, "25.00%"), (region, "50.00%")):
        assert f"(WER) | {score} | 2/2 | 2/2 |" in view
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
        split = section(report, field, by_task=True)
        assert "passage" in split and "25.00%" in split
        assert "word" in split and "75.00%" in split
    for unwanted in ("vs REF", "(MER)", "WCPM", "α"):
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
    assert not re.search(r"(?m)^### [\d.]+ Region × task", report)
    assert "| Region × task | Each field needs at least two" in report


def test_threshold_counts_eligible_children_per_metric_and_source() -> None:
    artifacts = {}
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
        artifacts=artifacts,
    )
    groups = json.loads(artifacts["results.json"])["by_grade"]
    assert list(groups) == ["Lower"]
    assert "B" not in groups["Lower"]["all_tasks"]["wcpm"]
    assert "mer" not in groups["Lower"]["all_tasks"]["independent"]
    grade = section(report, "grade")
    assert "33.33%" in grade and "50.00%" not in grade  # WER shown, MER hidden.
    assert "| Lower | A | 40.00 | 3/4 | 2/3 |" in grade
    assert "| Lower | B |" not in grade  # Only one eligible child.
    assert "(WER) | 33.33% | 3/4 | 2/3 |" in grade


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
    assert "HiddenGrade" not in report and "WCPM" not in report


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
    assert "(WER) | 40.00% | 5/5 | 4/4 |" in report


def test_region_only_column_and_task_interaction() -> None:
    artifacts = {}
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
        artifacts=artifacts,
    )
    assert "| Grade | Each field needs at least two distinct labels. |" in report
    assert "Results by grade" not in report
    assert "### 1.1 Region × task" in report
    assert "All tasks" not in report and "| Region | Source |" not in report
    region = section(report, "region", by_task=True)
    assert "charts/region-task-wcpm-1.svg" in region
    data = json.loads(artifacts["results.json"])
    assert "overall" not in data and "by_task" not in data and "by_grade" not in data
    for task in ("passage", "word"):
        for label, expected in [("North", 30), ("West", 10)]:
            group = data["by_region"][label]["by_task"][task]
            assert group["wcpm"]["B"]["mean"] == expected
            assert group["wcpm"]["B"]["coverage"]["children_included"] == 2
            assert "all_tasks" not in data["by_region"][label]
    assert "WCPM by child" not in report and "(WER)" not in report
    assert "| Child |" not in report and "Results by task" not in report


def test_metadata_is_only_joined_for_requested_dimension_and_rows() -> None:
    artifacts = {}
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
        artifacts=artifacts,
    )
    assert all(
        "Hidden" not in value and "Region" not in value for value in artifacts.values()
    )
    table = section(report, "grade")
    assert "### 2.1 Annotator B vs REF" in table
    assert "charts/grade-reference-1.svg" in table and "A vs REF" not in table
    assert "16.67%" in artifacts["grade-reference-1.svg"]
    data = json.loads(artifacts["results.json"])
    assert "by_region" not in data and "WCPM" not in report
    scores = data["by_grade"]["3"]["all_tasks"]["reference"]
    assert set(scores) == {"wer", "mer", "transcript-alpha"}
    assert scores["wer"]["components"] == pytest.approx({"b_vs_ref": 100 / 6})
    assert scores["wer"]["coverage"] == {
        "items_used": 3,
        "items_total": 3,
        "children_included": 2,
        "children_total": 2,
    }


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
    grade = section(report, "grade", by_task=True)
    total = "| Lower | Word error rate (WER) | 16.67% | 3/4 | 3/3 |"
    assert total in section(report, "grade")
    region = section(report, "region", by_task=True)
    assert "| North | passage | B | 30.00 | 2/3 | 2/2 |" in region
    split = "| Lower | passage | Word error rate (WER) | 25.00% |"
    assert f"{split} 2/3 | 2/2 |" in grade
    assert "| Lower | passage | B | 30.00 | 2/3 | 2/2 |" in grade
    assert "Upper" not in report and "West" not in report
    assert report.count("| Mean WCPM |") == 4


def test_default_and_all_limit_wcpm_to_grade_and_region_sections() -> None:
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
    artifacts = {}
    report = run(rows, meta, artifacts=artifacts)
    assert run(rows, meta, "--breakdown", "all") == report
    assert report.count("-wcpm-1.svg") == 4
    contents, body = report.split('<a id="section-1"></a>')
    assert "WCPM" not in contents.split("[3. Results by grade")[0]
    assert "WCPM" not in body.split("## 3. Results by grade")[0]
    assert "Each child counts equally" in report
    assert "private-" not in report and "| Child |" not in report
    assert "WCPM by child" not in report and "Child numbers" not in report
    order = ("grade-task", "region", "task", "grade", "region-task")
    options = [arg for view in order for arg in ("--breakdown", view)]
    assert run(rows, meta, *options) == report
    assert "## 5. Interpreting scores" in report
    for number, field in enumerate(("grade", "region"), start=3):
        assert f"## {number}. Results by {field}\n" in report
        assert f"### {number}.1 All tasks\n" in report
        title = f"{number}.2 {field.capitalize()} × task"
        assert f"### {title}\n" in report
        assert f"  - [{title}](#section-{number}-2)" in report
        assert f"#### {number}.2.1 Annotator A vs annotator B" in report
        assert f"Results by {field} and task" not in report
        for by_task in (False, True):
            table = section(report, field, by_task=by_task)
            prefix = field + ("-task" if by_task else "")
            for comparison in ("independent", "reference", "wcpm"):
                name = f"{prefix}-{comparison}-1.svg"
                assert f"charts/{name}" in table and name in artifacts
            assert "| Child |" not in table
    assert all(
        "private-" not in value and "red fox" not in value
        for value in artifacts.values()
    )
    data = json.loads(artifacts["results.json"])
    assert data["schema_version"] == 2
    assert data.pop("measures") == {
        "wer": {"unit": "percent"},
        "mer": {"unit": "percent"},
        "transcript-alpha": {"unit": "alpha"},
        "correctness-alpha": {"unit": "alpha"},
        "wcpm": {"unit": "words_per_minute"},
    }
    assert '"unit":' not in json.dumps(data)
    lower = data["by_grade"]["Lower"]["by_task"]["passage"]
    north = data["by_region"]["North"]["all_tasks"]
    assert lower["wcpm"]["REF"]["mean"] == north["wcpm"]["A"]["mean"] == 40
    assert lower["wcpm"]["REF"]["coverage"]["items_used"] == 5
    assert north["wcpm"]["A"]["coverage"]["items_used"] == 10
    assert "wcpm" not in data["overall"]
    assert all("wcpm" not in group for group in data["by_task"].values())


def test_wcpm_only_can_select_grade_alone() -> None:
    report = run(
        ROWS,
        META,
        "--breakdown",
        "grade",
        "--metric",
        "wcpm",
        "--min-children",
        "2",
    )
    assert "## 1. Results by grade" in report
    assert "Overall results" not in report and "| Child |" not in report
    assert "| Lower | A | 40.00 | 2/2 | 2/2 |" in section(report, "grade")
    assert "Results by region" not in report
    assert "Upper" not in report and "North" not in report


def test_task_only_skips_metadata_even_if_present_and_invalid() -> None:
    rows = [*ROWS, ROWS[0].replace("r1,001,passage", "r5,001,word")]
    report = run(rows, "001,Lower,North\n001,Upper,West", "--breakdown", "task")
    assert "## 2. Results by task" in report and "WCPM" not in report
    assert "children.csv" not in report and "WCPM by child" not in report
