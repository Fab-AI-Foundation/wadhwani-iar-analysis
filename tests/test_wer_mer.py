"""Word scoring regression cases from the IAR calculation notes."""

import pytest

from wadhwani_iar_analysis.adapters.wer_mer import normalize, rate


def test_word_normalisation() -> None:
    assert normalize("  IT'S  Café,\nwell-known!  ") == "it's café well known"
    assert normalize("cafe\u0301") == normalize("café")
    assert normalize("she’s here") == "she’s here"


@pytest.mark.parametrize("metric", ["wer", "mer"])
def test_pool_counts_across_items(metric: str) -> None:
    # One mistake over four units. Averaging the item percentages would give 50.
    pairs = [("cat", "cat", "dog"), ("a red fox", "a red fox", "a red fox")]
    assert rate(metric, pairs) == 25
    assert rate(metric, []) is None


@pytest.mark.parametrize("metric", ["wer", "mer"])
def test_reference_direction_and_insertions(metric: str) -> None:
    prompt = "the fox"
    a, b = "the red fox", "the fox"
    assert rate(metric, [(prompt, a, b)]) == pytest.approx(100 / 3)
    assert rate(metric, [(prompt, b, a)]) == 50


def test_same_reading_mistake_different_words() -> None:
    pairs = [("the red fox", "the green fox", "the blue fox")]
    assert rate("wer", pairs) == pytest.approx(100 / 3)
    assert rate("mer", pairs) == 0


def test_empty_reference_and_hypothesis() -> None:
    assert rate("wer", [("", "", "hello")]) is None
    assert rate("wer", [("", "", "hello"), ("", "cat", "dog")]) == 200
    assert rate("wer", [("cat", "cat", "")]) == 100
    assert rate("mer", [("cat", "cat", "")]) == 100


def test_invalid_metric() -> None:
    with pytest.raises(ValueError, match="Unknown error rate"):
        rate("invalid", [])


def test_combining_vowel_signs_distinguish_words() -> None:
    assert normalize("का, कि") == "का कि"
    assert rate("wer", [("", "का", "कि")]) == 100
