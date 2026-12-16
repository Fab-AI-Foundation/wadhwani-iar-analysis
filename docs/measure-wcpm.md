# Words correct per minute (WCPM)

WCPM estimates a child’s reading fluency. By default, the report scores [A, B and REF](../README.md#transcript-labels) separately.

$$
\text{Child WCPM} = 60 \times \frac{\text{total correct words}}{\text{total reading time in seconds}}
$$

For each child, add up the correct words and reading time across the same eligible recordings. Multiply by 60 to convert words per second to words per minute ([RTI International, *EGRA Toolkit*](https://shared.rti.org/content/early-grade-reading-assessment-egra-toolkit-second-edition), [section 10.3](https://inee.org/sites/default/files/resources/EGRA%20Toolkit%20V2%202016.pdf#page=134)).

## Worked example

In the [sample CSV](../README.md#transcripts), `child02` reads for 3 seconds. The prompt (CAN) is _the red fox_.

| Source | Transcript | Correct words ($C$) | Child WCPM |
| --- | --- | ---: | ---: |
| A (annotator 1) | _the red fox_ | 3 | 60 × 3/3 = **60** |
| B (annotator 2) | _the fox_ | 2 | 60 × 2/3 = **40** |
| REF (corrected transcript) | _the red fox_ | 3 | 60 × 3/3 = **60** |

WCPM counts only [correct matches](measure-wer-mer.md#counting-edits) ($C$).

## Run WCPM

An item needs the selected transcript, canonical text (CAN) and a positive, finite `duration_seconds`. A confirmed empty transcript (`<empty>`) scores zero. Missing transcripts (blank cells) are skipped.

Use the same reading time, including pauses, for all transcripts of an item. Transcripts alone cannot verify timing rules for hesitations or self-corrections.

Use `--wcpm-source` to select `a`, `b` or `reference` (REF). Repeat it to score several sources separately. This option leaves agreement scores unchanged.

```sh
# WCPM from REF only
uv run iar.py batch-001 --metric wcpm --wcpm-source reference
```
