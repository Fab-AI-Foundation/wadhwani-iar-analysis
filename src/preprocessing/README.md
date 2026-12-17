# Preprocessing

Add your conversion scripts here. Write separate UTF-8 CSVs. Replace `<batch>` with a name for the files you analyse together, such as `batch-001`.

| Data | Raw exports in their original format | Processed file |
| --- | --- | --- |
| [Transcripts](../../README.md#22-transcripts) | `input/raw/<batch>/transcripts/` | `input/processed/<batch>/transcripts/iar_joined.csv` |
| [Child metadata](../../README.md#23-child-metadata-optional) (optional) | `input/raw/<batch>/metadata/` | `input/processed/<batch>/metadata/children.csv` |

To create the folders in advance, run this optional command from the repository root.

```sh
uv run python -m wadhwani_iar_analysis.cmd init-batch batch-001
```

Add any extra dependencies with `uv add`.

## 1. Transcripts

Use `iar_joined.csv` to measure inter-annotator reliability and children’s reading fluency.

| Field | Requirements | What to enter | Example |
| --- | --- | --- | --- |
| `recording_id` | Every row | Unique ID for this item | `rec01` |
| `child_id` | Every row | Pseudonymous ID for the child | `child01` |
| `task_type` | For task breakdowns | Use consistent capitalisation. | `passage` |
| `canonical_text` | For [MER](../../docs/measure-wer-mer.md), [word-correctness α](../../docs/measure-alpha.md) and [WCPM](../../docs/measure-wcpm.md) | [CAN](../../README.md#21-transcript-labels) | _the red fox_ |
| `reference_text` | For agreement or WCPM using [REF](../../README.md#21-transcript-labels) | Corrected transcript | _the blue fox_ |
| `annotator_1_id` | If [A](../../README.md#21-transcript-labels) is present | ID of the first annotator | `A` |
| `annotator_1_text` | For scores using A | Annotator 1’s independent transcript | _the blue fox_ |
| `annotator_2_id` | If [B](../../README.md#21-transcript-labels) is present | ID of the second annotator | `B` |
| `annotator_2_text` | For scores using B | Annotator 2’s independent transcript | _the green fox_ |
| `duration_seconds` | For WCPM | Positive reading time in seconds, including pauses | `4` |

- Use the headers from the [sample CSV in the README](../../README.md#221-sample-csv) and put all transcripts for the same item on one row.
- Leave missing transcripts blank. For a confirmed empty transcript, write `<empty>` alone and preserve it during cleaning.
- Keep A and B in fixed columns with distinct annotator IDs. Transcribe the same segment per item, preserving the child’s mistakes and excluding teacher speech and instructions.

## 2. Child metadata

Use `children.csv` for [grade or region breakdowns](../../docs/breakdowns.md), including WCPM. A missing grade affects only breakdowns that use grade. The same applies to region.

| Field | Requirements | What to enter | Example |
| --- | --- | --- | --- |
| `child_id` | Every row | Use the same ID for each child in `children.csv` and `iar_joined.csv`, including leading zeros | `child01` |
| `grade` | For grade breakdowns | Child’s grade at assessment | `3` |
| `region` | For region breakdowns | Child’s region at assessment | `Region_A` |

- List each child once, as in the [sample metadata CSV](../../README.md#231-sample-metadata-csv).
- Leave unknown grades or regions blank.
- If needed, restrict access to `children.csv` separately.
- Keep names and any key linking names to IDs outside this repository. Git tracks the two [mock CSVs](../../input/processed/mock). Use a separate batch for real data.
