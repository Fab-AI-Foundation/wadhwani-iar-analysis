"""Word-level alpha regression tests with synthetic transcript pairs."""

import pytest

from wadhwani_iar_analysis.adapters.alpha import alpha

TRANSCRIPT = "transcript_alpha"
CORRECTNESS = "correctness_alpha"


@pytest.mark.parametrize("metric", [TRANSCRIPT, CORRECTNESS])
def test_repeated_prompt_worked_example(metric: str) -> None:
    pairs = [
        ("fi kho yi", "fi kho yi", "fi kho"),
        ("fi kho yi", "fi kho yi", "fi kho yi"),
        ("ma na", "ma na", "ma"),
        ("ma na", "ma na", "ma na"),
    ]
    # Do = 5/24. De = 37/56 when repeated prompts share the same ID.
    assert alpha(metric, pairs) == pytest.approx(76 / 111)
    swapped = [(prompt, b, a) for prompt, a, b in pairs]
    assert alpha(metric, swapped) == pytest.approx(76 / 111)


@pytest.mark.parametrize("metric", [TRANSCRIPT, CORRECTNESS])
def test_undefined_without_enough_data_or_variation(metric: str) -> None:
    assert alpha(metric, []) is None
    assert alpha(metric, [("the fox", "the fox", "fox")]) is None
    assert alpha(metric, [("the fox", "the fox", "the fox")] * 3) is None


def test_insertions_change_correctness_even_when_expected_words_match() -> None:
    pairs = [
        ("the cat", "the cat", "the big cat"),
        ("the cat", "the cat", "the cat"),
        ("the cat", "the dog", "the fox"),
    ]
    # CC/CIC, CC/CC and CS/CS. Do = 1/9, De = 16/45.
    assert alpha(CORRECTNESS, pairs) == pytest.approx(11 / 16)
    pairs[0] = ("the cat", "the big cat", "the big cat")
    assert alpha(CORRECTNESS, pairs) == 1


def test_task_qualifies_prompt_identity_only_for_correctness() -> None:
    pairs = [("cat", "cat", "dog"), ("cat", "cat", "cat")]
    ids = [("passage", "cat"), ("isolated", "cat")]
    assert alpha(CORRECTNESS, pairs) == pytest.approx(0)
    assert alpha(CORRECTNESS, pairs, prompt_ids=ids) == pytest.approx(2 / 5)
    assert alpha(TRANSCRIPT, pairs, prompt_ids=ids) == pytest.approx(0)


def test_no_prompt_needed_for_transcripts() -> None:
    pairs = [("", "word", "word"), ("", "another", "another")]
    assert alpha(TRANSCRIPT, pairs) == 1
    with pytest.raises(ValueError, match="requires a prompt"):
        alpha(CORRECTNESS, pairs)


def test_disagreement_can_exceed_random_baseline() -> None:
    pairs = [("word", "word", "other"), ("word", "other", "word")]
    assert alpha(TRANSCRIPT, pairs) == pytest.approx(-0.5)
