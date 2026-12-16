# Wadhwani IAR analysis

Measure word-level inter-annotator reliability (IAR) and children’s reading fluency.

## 1. Set up

Install dependencies from the repository root with [uv](https://docs.astral.sh/uv/).

```sh
uv sync
```

To try the analysis without preprocessing, run `uv run iar.py mock`. Reserve the [mock batch](input/processed/mock) for synthetic data only.

## 2. Preprocess the data

Keep the raw exports in their original formats. Use [your preprocessing scripts](src/preprocessing/README.md) to write separate UTF-8 CSVs. Give each set of files you analyse together a batch ID, such as `batch-001`.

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

Use **one row per item**, usually one recording of several words. Each item can have up to three transcripts (A, B and REF). Keep the child’s words and mistakes. Exclude teacher speech, instructions and unrelated conversation.

#### 2.2.1 Sample CSV

```csv
recording_id,child_id,task_type,canonical_text,reference_text,annotator_1_id,annotator_1_text,annotator_2_id,annotator_2_text,duration_seconds
rec01,child01,passage,the red fox,the blue fox,A,the blue fox,B,the green fox,4
rec02,child02,passage,the red fox,the red fox,A,the red fox,B,the fox,3
rec03,child03,passage,the red fox,the fox,A,the fox,B,the fox,5
```

- Use pseudonymous IDs and a unique `recording_id` per item.
- All transcripts for an item must cover the same segment. Use distinct `annotator_1_id` and `annotator_2_id` values.
- Leave missing transcripts blank. Use `<empty>` for a confirmed empty transcript (the child read no words).
- `duration_seconds` is the time the child spent reading the segment, including pauses. Only WCPM requires it.

### 2.3 Child metadata (optional)

To [break down scores by grade or region](docs/breakdowns.md), create `children.csv`. List each child once, even if they have multiple recordings. Use the same `child_id` for each child in `children.csv` and `iar_joined.csv`. Leave unknown grades or regions blank.

#### 2.3.1 Sample metadata CSV

```csv
child_id,grade,region
child01,3,Region_A
child02,4,Region_B
child03,3,Region_A
```

## 3. Run the analysis

### 3.1 Default run

```sh
uv run iar.py batch-001
```

With just the batch ID, the report includes all available metrics, comparison pairs and breakdowns.

Open `outputs/batch-001/run-001/report.md` for combined scores and charts. [`results.json`](docs/results.md) contains the individual comparisons and coverage. Each rerun creates a new folder (`run-002`, `run-003`, …).

### 3.2 Choose metrics

Use `--metric` to select a metric. Repeat it to combine metrics.

The requirements below apply to [A vs B](#21-transcript-labels) and WCPM. For comparisons with REF, see [Choose comparison pairs](#33-choose-comparison-pairs).

| Metric | `--metric` | What it measures | Requirements |
| --- | --- | --- | --- |
| [Word error rate (WER)](docs/measure-wer-mer.md) | `wer` | Word differences between transcripts | A and B |
| [Transcript α](docs/measure-alpha.md) | `transcript-alpha` | Agreement on words, adjusted for chance | A and B |
| [Mistake error rate (MER)](docs/measure-wer-mer.md) | `mer` | Differences between [edit marks](docs/measure-wer-mer.md#1-counting-edits) | A, B and [CAN](#21-transcript-labels) |
| [Word-correctness α](docs/measure-alpha.md) (experimental) | `correctness-alpha` | Agreement on [edit marks](docs/measure-wer-mer.md#1-counting-edits), adjusted for chance | A, B and CAN |
| [Words correct per minute (WCPM)](docs/measure-wcpm.md) | `wcpm` | Mean reading fluency by grade or region | One transcript (A, B or REF), CAN, `duration_seconds` > 0 and [grade or region](#23-child-metadata-optional) |

```sh
# WER and MER for A vs B only
uv run iar.py batch-001 --metric wer --metric mer --comparison independent
```

### 3.3 Choose comparison pairs

These options apply only to agreement metrics. The default is `--comparison both --annotator both`. MER and word-correctness α also require CAN for every comparison.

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

### 3.4 Choose breakdowns

Overall and standalone task tables show agreement scores. Grade and region tables also show mean WCPM, including when split by task.

Use `--breakdown` to select a view or repeat it to combine views. The default is [all available breakdowns](docs/breakdowns.md) (`--breakdown all`).

| Breakdown | `--breakdown` | Requirements |
| --- | --- | --- |
| Task | `task` | At least two distinct nonblank `task_type` labels |
| Grade or region | `grade`, `region` | At least two distinct nonblank values in the selected [metadata](#23-child-metadata-optional) field among matched children |
| Grade × task or region × task | `grade-task`, `region-task` | At least two distinct values per field among items with both labels |

For all five metrics, grade and region breakdowns require **five eligible children per score** by default, including when split by task. Adjust the minimum with `--min-children` (at least two).

The [sample metadata CSV](#231-sample-metadata-csv) has two children in grade 3.

```sh
uv run iar.py batch-001 --breakdown grade --min-children 2
```
