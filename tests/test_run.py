"""Check the public run command with synthetic transcript batches."""

import json
import subprocess
import sys
from collections.abc import Iterator
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from typer.testing import CliRunner

from wadhwani_iar_analysis.cmd import app

BATCH = Path("input/processed/batch-001")
CSV = BATCH / "transcripts" / "iar_joined.csv"
REPORT = Path("outputs/batch-001/run-001/report.md")
HEADER = (
    "recording_id,child_id,task_type,canonical_text,reference_text,"
    "annotator_1_id,annotator_1_text,annotator_2_id,annotator_2_text\n"
)
PAIR = "rec01,child01,passage,the fox,the big fox,rater1,the red fox,rater2,the fox\n"
ONLY_A = "rec02,child02,passage,night,night,rater1,night,,\n"


@pytest.fixture(autouse=True)
def isolated_batch() -> Iterator[None]:
    with TemporaryDirectory() as folder, chdir(folder):
        CSV.parent.mkdir(parents=True)
        yield


def run(*args: str) -> None:
    result = CliRunner().invoke(app, ["run", "batch-001", *args])
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    ("task", "prompt", "score"),
    [
        ("passage", "the red fox", "0.5455"),
        ("word", "the red fox", "0.5455"),
        ("", "The  RED fox!", "0.5455"),
        ("passage", "the brown fox", "0.8276"),
    ],
)
def test_correctness_alpha_matches_cleaned_can_across_tasks(
    task: str, prompt: str, score: str
) -> None:
    # Both transcripts on rec03 still give CDC when only the middle word changes.
    CSV.write_text(
        HEADER + "rec01,c1,passage,the red fox,the blue fox,"
        "A,the blue fox,B,the green fox\n"
        "rec02,c2,passage,the red fox,the red fox,A,the red fox,B,the fox\n"
        f"rec03,c3,{task},{prompt},the fox,A,the fox,B,the fox\n",
        encoding="utf-8",
    )
    run("-m", "correctness-alpha")
    report = REPORT.read_text(encoding="utf-8")
    row = "Word-correctness α (experimental)"
    assert f"{row} | {score} | 3/3 | 3/3 |" in report
    details = json.loads(REPORT.with_name("results.json").read_text(encoding="utf8"))
    components = details["overall"]["reference"]["correctness-alpha"]["components"]
    assert components["a_vs_ref"] == 1
    assert f"{components['b_vs_ref']:.4f}" == score
    assert ("Results by task" in report) == (task == "word")


def test_default_scores_and_privacy() -> None:
    CSV.write_text(HEADER + PAIR, encoding="utf-8")
    run()
    report = REPORT.read_text(encoding="utf-8")
    assert report.split("**Contents**\n\n")[1].split("\n\n")[0].splitlines() == [
        "- **[1. Annotator A vs annotator B](#section-1)**",
        "- **[2. Annotators A and B vs REF](#section-2)**",
        "- **[3. Interpreting scores](#section-3)**",
    ]
    # The extra word adds a mark as well as a word. Both rates combine 2/5.
    for metric in ("WER", "MER"):
        assert f"({metric}) | 40.00% | 1/1 | 1/1 |" in report
    assert "41.67%" not in report
    assert "16.67%" in report
    assert [line for line in report.splitlines() if line.startswith("##")] == [
        "## 1. Annotator A vs annotator B",
        "## 2. Annotators A and B vs REF",
        "## 3. Interpreting scores",
    ]
    assert "at least two items with paired transcripts" in report
    assert "N/A" in report  # One pair cannot establish alpha.
    for private in ("rec01", "child01", "rater1", "rater2", "fox"):
        assert private not in report


def test_nested_transcript_takes_precedence_over_legacy_csv() -> None:
    legacy = BATCH / "iar_joined.csv"
    legacy.write_text(HEADER + PAIR.replace("the red fox", "the fox"), encoding="utf-8")
    run("--comparison", "independent", "-m", "wer")
    first = REPORT.read_text(encoding="utf-8")
    assert first.startswith("# IAR report for `batch-001`")
    assert "(WER) | 0.00% | 1/1 | 1/1" in first

    CSV.write_text(HEADER + PAIR, encoding="utf-8")
    run("--comparison", "independent", "-m", "wer")
    second = (REPORT.parents[1] / "run-002/report.md").read_text(encoding="utf-8")
    assert second.startswith("# IAR report for `batch-001`")
    assert "40.00%" in second


@pytest.mark.parametrize("value", ["group1", '"unterminated'])
def test_metadata_cannot_change_standard_scores(value: str) -> None:
    data = HEADER.rstrip() + ",duration_seconds\n" + PAIR.rstrip() + ",3\n"
    CSV.write_text(data, encoding="utf-8")
    run()
    metadata = BATCH / "metadata" / "children.csv"
    metadata.parent.mkdir()
    metadata.write_text(f"child_id,group\nchild01,{value}", encoding="utf-8")
    run()
    before = REPORT.read_text(encoding="utf-8")
    after = (REPORT.parents[1] / "run-002/report.md").read_text(encoding="utf-8")
    if value == "group1":
        assert before == after
    else:
        assert "Could not read children.csv" in after
        assert "[3. Unavailable breakdowns](#section-3)" in after
        assert "[4. Interpreting scores](#section-4)" in after
        assert (
            before.split("## 1. ", 1)[1].split("## 3. Interpreting scores")[0]
            == after.split("## 1. ", 1)[1].split("## 3. Unavailable breakdowns")[0]
        )


def test_both_annotators_use_matched_items() -> None:
    CSV.write_text(HEADER + PAIR + ONLY_A, encoding="utf-8")
    run("--comparison", "reference", "--metric", "wer", "--metric", "mer")
    report = REPORT.read_text(encoding="utf-8")
    assert "(WER) | 33.33% | 1/2 | 1/2 |" in report
    assert "33.33%" in report
    assert "16.67%" in report
    assert "25.00%" not in report


def test_single_annotator_includes_unpaired_item() -> None:
    CSV.write_text(HEADER + PAIR + ONLY_A, encoding="utf-8")
    run("--comparison", "reference", "--annotator", "a", "--metric", "wer")
    report = REPORT.read_text(encoding="utf-8")
    assert "[1. Annotator A vs REF](#section-1)" in report
    assert "## 1. Annotator A vs REF" in report
    assert "Annotators A and B vs REF" not in report
    assert "(WER) | 25.00% | 2/2 | 2/2 |" in report
    assert "25.00%" in report  # One substitution across four reference words.
    assert "33.33%" not in report


def test_rerun_preserves_first_report() -> None:
    CSV.write_text(HEADER + PAIR, encoding="utf-8")
    run("--comparison", "independent", "--metric", "wer")
    first = REPORT.read_bytes()
    run("--metric", "transcript-alpha", "--metric", "correctness-alpha")
    second = (REPORT.parents[1] / "run-002/report.md").read_text(encoding="utf-8")
    assert REPORT.read_bytes() == first
    assert "N/A" in second
    assert "40.00%" not in second


@pytest.mark.parametrize(
    "contents",
    [None, "recording_id,child_id\nrec01,child01\n", HEADER + PAIR + PAIR],
    ids=["missing-csv", "invalid-header", "duplicate-recording"],
)
def test_invalid_batches_create_no_report(contents: str | None) -> None:
    if contents is not None:
        CSV.write_text(contents, encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "batch-001"])
    assert result.exit_code != 0
    assert not Path("outputs").exists()


def test_single_b_ignores_incomplete_unused_transcript() -> None:
    CSV.write_text(HEADER + PAIR.replace("rater1,", ","), encoding="utf-8")
    run("--comparison", "reference", "--annotator", "b", "-m", "wer")
    report = REPORT.read_text(encoding="utf-8")
    assert "B vs REF" in report and "A vs REF" not in report
    assert "33.33%" in report and "Mean" not in report


@pytest.mark.parametrize(
    ("annotator", "required"),
    [("a", "A and REF"), ("b", "B and REF"), ("both", "A, B and REF")],
)
def test_missing_prompts_and_references_do_not_hide_wer(
    annotator: str, required: str
) -> None:
    row = "rec01,child01,passage,,,A,one two,B,one\n"
    CSV.write_text(HEADER + row, encoding="utf-8")
    run("--annotator", annotator)
    report = REPORT.read_text(encoding="utf-8")
    assert "66.67%" in report
    assert "without CAN" in report
    assert f"No items have {required} (" in report
    assert "(MER) | N/A | 0/1 | 0/1" in report


def test_only_prompt_metrics_require_at_least_one_prompt() -> None:
    CSV.write_text(
        HEADER + PAIR.replace("passage,the fox,", "passage,,"), encoding="utf-8"
    )
    result = CliRunner().invoke(app, ["run", "batch-001", "-m", "mer"])
    assert result.exit_code != 0
    assert "canonical_text" in result.output
    assert not Path("outputs").exists()


def test_observed_empty_speech_is_included_but_blank_transcript_is_missing() -> None:
    silent = "rec03,child03,passage,night,night,rater1,night,rater2,<empty>\n"
    CSV.write_text(HEADER + PAIR + ONLY_A + silent, encoding="utf-8")
    run("--comparison", "independent", "-m", "wer")
    report = REPORT.read_text(encoding="utf-8")
    assert "(WER) | 66.67% | 2/3 | 2/3" in report


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("<empty>", "fox", "N/A | 100.00% | 200.00%"),
        ("fox", "<empty>", "100.00% | N/A | 200.00%"),
        ("<empty>", "<empty>", "N/A | N/A | N/A"),
    ],
)
def test_combined_wer_keeps_edits_with_no_reference_words(
    a: str, b: str, expected: str
) -> None:
    CSV.write_text(HEADER + f"rec01,child01,word,,,A,{a},B,{b}\n", encoding="utf-8")
    run("--comparison", "independent", "-m", "wer")
    report = REPORT.read_text(encoding="utf-8")
    left, right, combined = expected.split(" | ")
    assert f"(WER) | {combined} | 1/1 | 1/1 |" in report
    data = json.loads(REPORT.with_name("results.json").read_text(encoding="utf8"))
    values = data["overall"]["independent"]["wer"]["components"]
    assert values["a_as_reference"] == (None if left == "N/A" else 100)
    assert values["b_as_reference"] == (None if right == "N/A" else 100)
    assert "zero reference words" in report


def test_empty_tag_and_spoken_word_empty_score_differently() -> None:
    CSV.write_text(
        HEADER.rstrip() + ",duration_seconds\n"
        "r1,c1,word,empty,<empty>,A,empty,B, <EMPTY> ,2\n"
        "r2,c1,word,empty,empty,A,empty,B,empty,2\n",
        encoding="utf-8",
    )
    run()
    report = REPORT.read_text(encoding="utf-8")
    assert "(WER) | 66.67% | 2/2 | 1/1" in report
    assert "(MER) | 50.00% | 2/2 | 1/1" in report
    assert "Transcript α | 0.0000 | 2/2 | 1/1 |" in report
    assert "Word-correctness α (experimental) | 0.0000 | 2/2 | 1/1 |" in report
    assert "WCPM" not in report


@pytest.mark.parametrize("text", ["[empty]", "private <empty>"])
def test_invalid_empty_tag_identifies_cell_without_repeating_text(text: str) -> None:
    CSV.write_text(HEADER + PAIR.replace("the red fox", text), encoding="utf-8")
    result = CliRunner().invoke(app, ["run", "batch-001"])
    assert result.exit_code != 0
    assert "iar_joined.csv line 2, annotator_1_text" in result.output
    assert "<empty>" in result.output and "private" not in result.output
    assert not REPORT.exists()


def test_readme_batch_through_handover_script() -> None:
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    example = readme.split("```csv\n", 1)[1].split("```", 1)[0]
    CSV.write_text(example, encoding="utf-8")
    subprocess.run([sys.executable, str(root / "iar.py"), "batch-001"], check=True)
    report = REPORT.read_text(encoding="utf-8")
    scores, guide = report.split("Interpreting scores\n", 1)
    score_rows = [line for line in scores.splitlines() if line.startswith("|")]
    for label in ("(WER)", "(MER)", "Transcript α", "Word-correctness α"):
        assert sum(label in row for row in score_rows) == 2
    assert guide.count("](../../../docs/") == 4
    assert "maximum distance of 1" in guide
    assert "WCPM" not in report
    labels_link = "../../../README.md#21-transcript-labels"
    assert f"[Transcript labels (A, B, CAN, REF)]({labels_link})" in report
    target, anchor = labels_link.split("#")
    assert (root / REPORT.parent / target).resolve() == root / "README.md"
    heading = "2.1 Transcript labels"
    assert f"### {heading}" in readme
    assert heading.lower().replace(".", "").replace(" ", "-") == anchor
    assert '<a id="transcript-labels"></a>' in readme
    coverage = "Items used | Children included |"
    assert report.count(f"| Measure | Combined | {coverage}") == 2
    assert "A as reference" not in report and "B as reference" not in report
    assert "| A vs REF |" not in report and "| B vs REF |" not in report
    details = json.loads(REPORT.with_name("results.json").read_text(encoding="utf8"))
    assert "wcpm" not in details["measures"]
    independent = details["overall"]["independent"]
    assert independent["wer"]["combined"] == pytest.approx(400 / 15)
    assert independent["wer"]["components"] == pytest.approx(
        {"a_as_reference": 25, "b_as_reference": 200 / 7}
    )
    assert independent["mer"]["components"] == pytest.approx(
        {"a_as_reference": 100 / 9, "b_as_reference": 100 / 9}
    )
    assert independent["transcript-alpha"]["components"] == {}
    assert details["overall"]["reference"]["wer"]["components"] == {
        "a_vs_ref": 0,
        "b_vs_ref": 25,
    }
    assert report.count("**Combined** pools both directions") == 1
    assert "Swapping A and B leaves α unchanged" in report
    # Count edits and words across all three items and both directions.
    assert "(WER) | 26.67% | 3/3 | 3/3 |" in report  # 4/15
    assert "(MER) | 11.11% | 3/3 | 3/3 |" in report  # 2/18
    assert "(WER) | 12.50% | 3/3 | 3/3 |" in report  # 2/16
    assert "averages the two directions" not in report
    assert "0.5833" in report  # Transcript alpha, mean of 1 and 1/6.
    assert "N/A" not in report


@pytest.mark.parametrize(
    ("metric", "guide", "direction"),
    [
        ("wer", "measure-wer-mer.md#2-word-error-rate-wer", "Lower"),
        ("mer", "measure-wer-mer.md#3-mistake-error-rate-mer", "Lower"),
        ("transcript-alpha", "measure-alpha.md#2-transcript-α", "Higher"),
        (
            "correctness-alpha",
            "measure-alpha.md#3-word-correctness-α-experimental",
            "Higher",
        ),
        ("wcpm", "measure-wcpm.md", "Higher"),
    ],
)
def test_interpretation_matches_selected_measure(
    metric: str, guide: str, direction: str
) -> None:
    data = HEADER.rstrip() + ",duration_seconds\n" + PAIR.rstrip() + ",3\n"
    if metric == "wcpm":
        for index in (2, 3):
            row = PAIR.replace("01", f"0{index}")
            data += row.rstrip() + ",3\n"
        metadata = BATCH / "metadata" / "children.csv"
        metadata.parent.mkdir()
        metadata.write_text(
            "child_id,grade\nchild01,3\nchild02,3\nchild03,4\n", encoding="utf-8"
        )
    CSV.write_text(data, encoding="utf-8")
    if metric == "wcpm":
        run("-m", metric, "--wcpm-source", "a", "--min-children", "2")
    else:
        run("-m", metric, "--comparison", "independent")
    report = REPORT.read_text(encoding="utf-8")
    data = json.loads(REPORT.with_name("results.json").read_text(encoding="utf8"))
    assert list(data["measures"]) == [metric]
    interpretation = report.split("Interpreting scores\n", 1)[1]
    assert interpretation.count("](../../../docs/") == 1
    assert f"](../../../docs/{guide}) | **{direction}**" in interpretation
    assert ("α scale" in interpretation) == metric.endswith("-alpha")
    assert ("inflate" in interpretation) == (metric == "correctness-alpha")
    assert ("Mean WCPM" in interpretation) == (metric == "wcpm")
    assert "Combined α" not in interpretation
    assert "against REF" not in interpretation
