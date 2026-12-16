"""ASR word-error and reading-mistake counts."""

from dataclasses import dataclass

from jiwer import process_words

from .dp_align import dp_align
from .text import text_normalize


@dataclass
class Counts:
    S: int
    D: int
    I: int  # noqa: E741 - ASR insertion count in S/D/I/C/N
    C: int
    N: int  # tokens in TRUTH after normalization


def score_error_rate(truth: str, hyp: str) -> Counts:
    t = text_normalize(truth or "")
    h = text_normalize(hyp or "")

    if not t.strip():
        # Insertions still contribute to the pooled numerator.
        i_only = len(h.split()) if h.strip() else 0
        return Counts(S=0, D=0, I=i_only, C=0, N=0)

    res = process_words(t, h)
    return Counts(
        S=res.substitutions,
        D=res.deletions,
        I=res.insertions,
        C=res.hits,
        N=res.hits + res.substitutions + res.deletions,
    )


def get_csid_sequence(truth: str, hyp: str) -> list[str]:
    can_norm = text_normalize(truth or "")
    other_norm = text_normalize(hyp or "")

    can_list = can_norm.split()
    other_list = other_norm.split()

    _, alignment = dp_align(can_list, other_list, output_align=True)
    return [item[2] for item in alignment]


def score_mistake_error_rate(can: str, ref: str, hyp: str) -> Counts:
    ref_to_can = get_csid_sequence(can, ref)
    hyp_to_can = get_csid_sequence(can, hyp)

    mer_errors, _ = dp_align(ref_to_can, hyp_to_can, output_align=True)

    return Counts(
        S=mer_errors.n_sub,
        D=mer_errors.n_del,
        I=mer_errors.n_ins,
        C=mer_errors.n_match,
        N=mer_errors.n_total,
    )
