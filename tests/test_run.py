"""Check the public run command with synthetic transcript batches."""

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
REPORT = Path("outputs/batch-001/report.md")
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
    row = "Word-correctness α (experimental) | 3/3 | 3/3"
    assert f"{row} | {score} |" in report
    assert f"{row} | 1.0000 | {score} |" in report
    assert ("Results by task" in report) == (task == "word")


def test_default_scores_and_privacy() -> None:
    CSV.write_text(HEADER + PAIR, encoding="utf-8")
    run()
    report = REPORT.read_text(encoding="utf-8")
    # The extra word adds a mark as well as a word. Both rates combine 2/5.
    for metric in ("WER", "MER"):
        assert f"({metric}) | 1/1 | 1/1 | 33.33% | 50.00% | 40.00% |" in report
    assert "41.67%" not in report
    assert "16.67%" in report
    assert [line for line in report.splitlines() if line.startswith("##")] == [
        "## 1. Independent transcripts",
        "## 2. Against REF",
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
    assert "(WER) | 1/1 | 1/1 | 0.00%" in first

    CSV.write_text(HEADER + PAIR, encoding="utf-8")
    run("--comparison", "independent", "-m", "wer")
    second = REPORT.with_name("report-2.md").read_text(encoding="utf-8")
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
    after = REPORT.with_name("report-2.md").read_text(encoding="utf-8")
    if value == "group1":
        assert before == after
    else:
        assert "Could not read children.csv" in after
        assert (
            before.split("## 4. Interpreting scores")[0]
            == after.split("## 4. Unavailable breakdowns")[0]
        )


def test_both_annotators_use_matched_items() -> None:
    CSV.write_text(HEADER + PAIR + ONLY_A, encoding="utf-8")
    run("--comparison", "reference", "--metric", "wer", "--metric", "mer")
    report = REPORT.read_text(encoding="utf-8")
    assert "(WER) | 1/2 | 1/2 |" in report
    assert "33.33%" in report
    assert "16.67%" in report
    assert "25.00%" not in report


def test_single_annotator_includes_unpaired_item() -> None:
    CSV.write_text(HEADER + PAIR + ONLY_A, encoding="utf-8")
    run("--comparison", "reference", "--annotator", "a", "--metric", "wer")
    report = REPORT.read_text(encoding="utf-8")
    assert "(WER) | 2/2 | 2/2 |" in report
    assert "25.00%" in report  # One substitution across four reference words.
    assert "33.33%" not in report


def test_rerun_preserves_first_report() -> None:
    CSV.write_text(HEADER + PAIR, encoding="utf-8")
    run("--comparison", "independent", "--metric", "wer")
    first = REPORT.read_bytes()
    run("--metric", "transcript-alpha", "--metric", "correctness-alpha")
    second = REPORT.with_name("report-2.md").read_text(encoding="utf-8")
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


def test_missing_prompts_and_references_do_not_hide_wer() -> None:
    row = "rec01,child01,passage,,,A,one two,B,one\n"
    CSV.write_text(HEADER + row, encoding="utf-8")
    run()
    report = REPORT.read_text(encoding="utf-8")
    assert "66.67%" in report
    assert "without CAN" in report
    assert "Unavailable" in report
    assert "(MER) | 0/1 | 0/1 | N/A" in report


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
    assert "(WER) | 2/3 | 2/3 | 50.00% | 100.00% | 66.67%" in report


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
    assert f"(WER) | 1/1 | 1/1 | {expected} |" in report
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
    assert "(WER) | 2/2 | 1/1 | 50.00% | 100.00% | 66.67%" in report
    assert "(MER) | 2/2 | 1/1 | 50.00% | 50.00% | 50.00%" in report
    assert "Transcript α | 2/2 | 1/1 | — | — | 0.0000 |" in report
    assert "Word-correctness α (experimental) | 2/2 | 1/1 | — | — | 0.0000 |" in report
    assert "| A | 2/2 | 1/1 | 30.00 |" in report
    assert "| B | 2/2 | 1/1 | 15.00 |" in report
    assert "| REF | 2/2 | 1/1 | 15.00 |" in report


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
    for label in ("(WER)", "(MER)", "Transcript α", "Word-correctness α"):
        assert (
            sum(label in line for line in report.splitlines() if line.startswith("|"))
            == 2
        )
    labels_link = "../../README.md#21-transcript-labels"
    assert f"[Transcript labels (A, B, CAN, REF)]({labels_link})" in report
    target, anchor = labels_link.split("#")
    assert (root / REPORT.parent / target).resolve() == root / "README.md"
    heading = "2.1 Transcript labels"
    assert f"### {heading}" in readme
    assert heading.lower().replace(".", "").replace(" ", "-") == anchor
    assert '<a id="transcript-labels"></a>' in readme
    assert "| A as reference | B as reference | A vs B |" in report
    assert "| A vs REF | B vs REF | Combined |" in report
    assert "| REF | 3/3 | 3/3 | 38.00 |" in report
    assert "| B | 3/3 | 3/3 | 31.33 |" in report
    # Count edits and words across all three items and both directions.
    assert "(WER) | 3/3 | 3/3 | 25.00% | 28.57% | 26.67% |" in report  # 4/15
    assert "(MER) | 3/3 | 3/3 | 11.11% | 11.11% | 11.11% |" in report  # 2/18
    assert "(WER) | 3/3 | 3/3 | 0.00% | 25.00% | 12.50% |" in report  # 2/16
    assert "averages the two directions" not in report
    assert "0.5833" in report  # Transcript alpha, mean of 1 and 1/6.
    assert "N/A" not in report
