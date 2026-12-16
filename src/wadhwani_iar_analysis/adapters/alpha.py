"""Pooled word-level Krippendorff's alpha for one transcript pair per item.

Word-correctness alpha is experimental. Within a prompt, compare sequences
of edit marks (C, S, D, I) using normalized edit distance. Assign distance
one across different prompts. Diverse prompts can inflate this score.
"""

from collections import Counter, defaultdict
from itertools import combinations
from math import comb, fsum

from rapidfuzz.distance.Levenshtein import normalized_distance

from wadhwani_iar_analysis.original_code.wer_mer.metrics import get_csid_sequence


def alpha(metric: str, pairs: list[tuple[str, str, str]]) -> float | None:
    """Score cleaned (prompt, first transcript, second transcript) triples.

    Only the cleaned prompt defines a group for word-correctness alpha.
    Transcript alpha compares words across all prompts.
    """
    if metric not in {"transcript_alpha", "correctness_alpha"}:
        raise ValueError(f"Unknown alpha metric: {metric}")
    if len(pairs) < 2:
        return None

    groups: dict[str, Counter[tuple[str, ...]]] = defaultdict(Counter)
    distances = []
    for prompt, first, second in pairs:
        if metric == "correctness_alpha":
            if not prompt.strip():
                raise ValueError("Word-correctness alpha requires a prompt (CAN).")
            group = prompt
            left = tuple(get_csid_sequence(prompt, first))
            right = tuple(get_csid_sequence(prompt, second))
        else:
            group = ""
            left, right = tuple(first.split()), tuple(second.split())

        distances.append(normalized_distance(left, right))
        groups[group].update((left, right))

    # Each item contributes one distance and two pooled sequences.
    # Count duplicates by frequency and avoid materializing a distance matrix.
    observed = fsum(distances) / len(pairs)
    total_pairs = comb(2 * len(pairs), 2)
    cross_prompt_pairs = total_pairs - sum(comb(g.total(), 2) for g in groups.values())
    within_prompt_sum = fsum(
        n * m * normalized_distance(x, y)
        for counts in groups.values()
        for (x, n), (y, m) in combinations(counts.items(), 2)
    )
    expected = (cross_prompt_pairs + within_prompt_sum) / total_pairs
    return 1 - observed / expected if expected else None
