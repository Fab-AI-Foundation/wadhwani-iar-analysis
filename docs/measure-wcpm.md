# Words correct per minute (WCPM)

The report shows mean reading fluency by [grade or region](breakdowns.md), optionally split by task. Each eligible child counts equally within a group. [A, B and REF](../README.md#21-transcript-labels) are scored separately.

$$
\text{Child WCPM} = 60 \times \frac{\text{total correct words}}{\text{total reading time in seconds}}
$$

Count [correct matches](measure-wer-mer.md#1-counting-edits) ($C$) using WER alignment against [CAN](../README.md#21-transcript-labels). Within each group, sum each child’s $C$ and reading time across the same eligible recordings. Multiply by 60 to convert words per second to words per minute ([RTI International, *EGRA Toolkit*](https://shared.rti.org/content/early-grade-reading-assessment-egra-toolkit-second-edition), [section 10.3](https://inee.org/sites/default/files/resources/EGRA%20Toolkit%20V2%202016.pdf#page=134)).

## 1. Worked example

In the [sample data](../README.md#221-sample-csv), REF shows that both [grade 3 children](../README.md#231-sample-metadata-csv) read two words correctly. Their reading times were 4 and 5 seconds.

$$
\text{Grade 3 mean WCPM} = \frac{60 \times (2/4) + 60 \times (2/5)}{2} = 27
$$

## 2. Run WCPM

Each child included in a group mean needs a matching grade or region in [`children.csv`](../src/preprocessing/README.md#2-child-metadata) and at least one eligible item.

Each item needs the selected transcript, CAN and a positive, finite `duration_seconds`. A confirmed empty transcript (`<empty>`) contributes zero correct words and its reading time. Blank transcripts are skipped.

Use the same reading time, including pauses, for all transcripts of an item. Transcripts alone cannot verify timing rules for hesitations or self-corrections.

Use `--wcpm-source` to select `a`, `b` or `reference` (REF). Repeat it to score several sources separately. This option leaves agreement scores unchanged.

```sh
# Grade 3 example with the minimum lowered from five children to two
uv run iar.py batch-001 --metric wcpm --wcpm-source reference --breakdown grade --min-children 2
```
