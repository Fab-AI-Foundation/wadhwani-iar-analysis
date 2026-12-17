# Analysis results

## 1. Run folder

Run `uv run iar.py mock` to reproduce these examples. Open `report.md` in Markdown preview. When sharing, keep `results.json` and the optional `charts/` folder beside it. Links to the metric guides rely on the repository layout.

## 2. Read a score

In the mock run, `overall.reference.wer` compares [A and B with REF](../README.md#21-transcript-labels). The report shows **4.01%**. Open `results.json` for the separate comparisons and coverage behind each table or chart.

| Field | Meaning | Example |
| --- | --- | --- |
| `combined` | The agreement score shown in the report | 4.01% WER |
| `components` | The separate comparisons behind that score | A vs REF = 3.36%, B vs REF = 4.66% |
| `coverage` | Items and children included in this score | 195 of 200 items, 18 of 18 children |

[WER and MER](measure-wer-mer.md) pool edit counts and reference totals. [Alpha](measure-alpha.md) uses the `alpha` unit for a coefficient. Independent α has one score, so `components` is empty. Against REF, the mean requires two defined α scores. If you select one annotator, `combined` holds that annotator’s score.

## 3. JSON structure

In schema version 2, `measures` lists the unit once for each reported measure. For example, `measures.wer.unit` is `percent`, so a WER of 4.01 means 4.01%.

Each [breakdown](breakdowns.md) contains the selected comparisons. By default, `independent` compares A with B and `reference` compares each annotator with REF. Both cover the same four agreement measures when eligible. Angle brackets stand for labels from the input files.

```text
results.json
├── schema_version: 2
├── batch
├── items
├── children
├── min_children
├── measures
│   ├── wer
│   │   └── unit: "percent"
│   ├── mer
│   │   └── unit: "percent"
│   ├── transcript-alpha
│   │   └── unit: "alpha"
│   ├── correctness-alpha
│   │   └── unit: "alpha"
│   └── wcpm
│       └── unit: "words_per_minute"
├── overall
│   ├── independent
│   └── reference
├── by_task
│   └── <task>
│       ├── independent
│       └── reference
├── by_grade
│   └── <grade>
│       ├── all_tasks
│       └── by_task
│           └── <task>
├── by_region
│   └── <region>
│       ├── all_tasks
│       └── by_task
│           └── <task>
└── unavailable (optional)
    └── <breakdown> → reason
```

Grade and region groups can include `independent`, `reference`, `wcpm` and `items_without_valid_duration` at both levels. The examples below round values to four decimal places. JSON keeps full precision. `null` means undefined. Scores below the child minimum are omitted.

### 3.1 Independent transcripts

For WER and MER, A and B take turns as the scoring reference.

<details>
<summary>Expand all four measures under <code>overall.independent</code></summary>

```text
└── independent
    ├── wer
    │   ├── combined: 7.8776
    │   ├── components
    │   │   ├── a_as_reference: 7.8636
    │   │   └── b_as_reference: 7.8916
    │   └── coverage
    │       ├── items_used: 196
    │       ├── items_total: 200
    │       ├── children_included: 18
    │       └── children_total: 18
    ├── mer
    │   ├── combined: 7.6561
    │   ├── components
    │   │   ├── a_as_reference: 7.6517
    │   │   └── b_as_reference: 7.6606
    │   └── coverage
    │       ├── items_used: 196
    │       ├── items_total: 200
    │       ├── children_included: 18
    │       └── children_total: 18
    ├── transcript-alpha
    │   ├── combined: 0.867
    │   ├── components: {}
    │   └── coverage
    │       ├── items_used: 196
    │       ├── items_total: 200
    │       ├── children_included: 18
    │       └── children_total: 18
    └── correctness-alpha
        ├── combined: 0.8686
        ├── components: {}
        └── coverage
            ├── items_used: 196
            ├── items_total: 200
            ├── children_included: 18
            └── children_total: 18
```

</details>

### 3.2 Comparisons with REF

REF stays fixed. Each measure has a separate score for each selected annotator.

<details open>
<summary>All four measures under <code>overall.reference</code></summary>

```text
└── reference
    ├── wer
    │   ├── combined: 4.0061
    │   ├── components
    │   │   ├── a_vs_ref: 3.3562
    │   │   └── b_vs_ref: 4.6561
    │   └── coverage
    │       ├── items_used: 195
    │       ├── items_total: 200
    │       ├── children_included: 18
    │       └── children_total: 18
    ├── mer
    │   ├── combined: 4.0005
    │   ├── components
    │   │   ├── a_vs_ref: 3.4356
    │   │   └── b_vs_ref: 4.5654
    │   └── coverage
    │       ├── items_used: 195
    │       ├── items_total: 200
    │       ├── children_included: 18
    │       └── children_total: 18
    ├── transcript-alpha
    │   ├── combined: 0.9327
    │   ├── components
    │   │   ├── a_vs_ref: 0.9336
    │   │   └── b_vs_ref: 0.9318
    │   └── coverage
    │       ├── items_used: 195
    │       ├── items_total: 200
    │       ├── children_included: 18
    │       └── children_total: 18
    └── correctness-alpha
        ├── combined: 0.9331
        ├── components
        │   ├── a_vs_ref: 0.9335
        │   └── b_vs_ref: 0.9327
        └── coverage
            ├── items_used: 195
            ├── items_total: 200
            ├── children_included: 18
            └── children_total: 18
```

</details>

### 3.3 Fluency by grade or region

[WCPM](measure-wcpm.md) uses `mean` for the group average in words per minute, separately for A, B and REF. `items_without_valid_duration` counts items excluded from WCPM because their reading duration is missing or invalid. These items can still contribute to agreement scores.

<details>
<summary>Expand the fluency fields under <code>by_grade.3.by_task.passage</code></summary>

```text
├── wcpm
│   ├── A
│   │   ├── mean: 33.1825
│   │   └── coverage
│   │       ├── items_used: 11
│   │       ├── items_total: 11
│   │       ├── children_included: 11
│   │       └── children_total: 11
│   ├── B
│   │   ├── mean: 32.782
│   │   └── coverage
│   │       ├── items_used: 10
│   │       ├── items_total: 11
│   │       ├── children_included: 10
│   │       └── children_total: 11
│   └── REF
│       ├── mean: 33.4822
│       └── coverage
│           ├── items_used: 11
│           ├── items_total: 11
│           ├── children_included: 11
│           └── children_total: 11
└── items_without_valid_duration: 0
```

</details>
