# Wadhwani IAR analysis

Measure word-level inter-annotator reliability (IAR) and children’s reading fluency.

## 1. Set up

From the repository root, install dependencies with [uv](https://docs.astral.sh/uv/) 0.11.8 or later.

```sh
uv sync
```

Try the included [synthetic data](input/processed/mock) without preprocessing.

```sh
uv run iar.py mock
```

Open `report.md` at the path printed by the command. **Use a separate batch for real data.** Git tracks both CSVs in `mock`.

## 2. Preprocess the data

Choose a batch ID for the files you analyse together, such as `batch-001`. Keep raw exports in their original formats. Add your conversion scripts to [`src/preprocessing/`](src/preprocessing/README.md) and run them to create the UTF-8 CSVs below.

```text
input/
├── raw/batch-001/
│   ├── transcripts/
│   └── metadata/
└── processed/batch-001/
    ├── transcripts/iar_joined.csv
    └── metadata/children.csv       (optional)
```

<a id="transcript-labels"></a>

### 2.1 Transcript labels

| Label | CSV field | Meaning | Example (`rec01`) |
| --- | --- | --- | --- |
| **A** | `annotator_1_text` | Annotator 1’s independent transcript | _the blue fox_ |
| **B** | `annotator_2_text` | Annotator 2’s independent transcript | _the green fox_ |
| **CAN** | `canonical_text` | Canonical text (the prompt) | _the red fox_ |
| **REF** | `reference_text` | Corrected transcript of what the child said, including mistakes | _the blue fox_ |

### 2.2 Transcripts

In `iar_joined.csv`, use **one row per item**, usually a recording of several words. Keep the child’s words and mistakes. Exclude teacher speech, instructions and unrelated conversation.

#### 2.2.1 Sample CSV

```csv
recording_id,child_id,task_type,canonical_text,reference_text,annotator_1_id,annotator_1_text,annotator_2_id,annotator_2_text,duration_seconds
rec01,child01,passage,the red fox,the blue fox,A,the blue fox,B,the green fox,4
rec02,child02,passage,the red fox,the red fox,A,the red fox,B,the fox,3
rec03,child03,passage,the red fox,the fox,A,the fox,B,the fox,5
```

- Use pseudonymous IDs and a unique `recording_id` per item.
- A, B and REF must cover the same segment. Keep A and B in fixed columns with distinct annotator IDs.
- Leave missing transcripts blank. Use `<empty>` for a confirmed empty transcript (the child read no words).
- `duration_seconds` is the time the child spent reading the segment, including pauses. Only WCPM requires it.

### 2.3 Child metadata (optional)

For [grade or region breakdowns](docs/breakdowns.md), including WCPM, list each child once in `children.csv`. Match `child_id` to `iar_joined.csv` and leave unknown grades or regions blank.

#### 2.3.1 Sample metadata CSV

```csv
child_id,grade,region
child01,3,Region_A
child02,4,Region_B
child03,3,Region_A
```

## 3. Run the analysis

### 3.1 Default run

Replace `batch-001` with your batch ID. The default run includes all available metrics, comparison pairs and breakdowns.

```sh
uv run iar.py batch-001
```

### 3.2 Choose metrics

Use `--metric` once per metric. The table lists requirements for [A vs B](#21-transcript-labels) and WCPM. For REF, see [comparison pairs](#33-choose-comparison-pairs).

| Metric | `--metric` | What it measures | Requirements |
| --- | --- | --- | --- |
| [Word error rate (WER)](docs/measure-wer-mer.md) | `wer` | Word differences between transcripts | A and B |
| [Transcript α](docs/measure-alpha.md) | `transcript-alpha` | Agreement on words, adjusted for chance | A and B |
| [Mistake error rate (MER)](docs/measure-wer-mer.md) | `mer` | Differences between [edit marks](docs/measure-wer-mer.md#1-counting-edits) | A, B and [CAN](#21-transcript-labels) |
| [Word-correctness α](docs/measure-alpha.md) (experimental) | `correctness-alpha` | Agreement on edit marks, adjusted for chance | A, B and CAN |
| [Words correct per minute (WCPM)](docs/measure-wcpm.md) | `wcpm` | Mean reading fluency by grade or region | A, B or REF plus CAN, positive `duration_seconds` and [grade or region](#23-child-metadata-optional) |

```sh
# WER and MER for A vs B only
uv run iar.py batch-001 --metric wer --metric mer --comparison independent
```

### 3.3 Choose comparison pairs

These options control agreement scores. The default is `--comparison both --annotator both`. MER and word-correctness α also require CAN.

| Comparison | Options | Requirements |
| --- | --- | --- |
| A vs B | `--comparison independent` | A and B |
| A vs REF and B vs REF | `--comparison reference` | A, B and REF |
| A vs REF only | `--comparison reference --annotator a` | A and REF |
| B vs REF only | `--comparison reference --annotator b` | B and REF |

```sh
# WER for A vs REF only
uv run iar.py batch-001 --metric wer --comparison reference --annotator a
```

WCPM scores each available source separately. Use `--wcpm-source` once per selected source (`a`, `b` or `reference` for REF).

### 3.4 Choose breakdowns

The default is [all available breakdowns](docs/breakdowns.md) (`--breakdown all`). Repeat `--breakdown` to select several. Overall agreement scores remain included. WCPM appears only by grade or region, including their task splits.

| Breakdown | `--breakdown` | Requirements |
| --- | --- | --- |
| Task | `task` | At least two distinct nonblank `task_type` labels |
| Grade or region | `grade`, `region` | At least two distinct nonblank values in the selected [metadata](#23-child-metadata-optional) field among matched children |
| Grade × task or region × task | `grade-task`, `region-task` | At least two distinct values per field among items with both labels |

For all five metrics, grade and region breakdowns require **five eligible children per score** by default, including task splits. To see grade 3 in the [sample data](#231-sample-metadata-csv), lower the minimum to two.

```sh
uv run iar.py batch-001 --breakdown grade --min-children 2
```

## 4. Read the results

The first run saves [these files](docs/results.md) in `outputs/<batch>/run-001/`. Reruns create `run-002/`, `run-003/` and so on.

- **`report.md`** shows combined agreement scores and available WCPM means in tables or charts. Open it in Markdown preview.
- **`results.json`** includes unrounded scores, individual comparisons and coverage.
- **`charts/`** contains SVG files when the report uses charts. Keep it beside `report.md` when sharing.
