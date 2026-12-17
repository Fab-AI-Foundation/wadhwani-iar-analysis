# Breakdowns

## 1. Default run

```sh
uv run iar.py mock
```

The [mock batch](../input/processed/mock) includes multiple tasks, grades and regions. The default (`--breakdown all`) includes every available view.

| View | [WER](measure-wer-mer.md) | [MER](measure-wer-mer.md) | [Transcript α](measure-alpha.md) | [Word-correctness α](measure-alpha.md) (experimental) | [WCPM](measure-wcpm.md) | Selection |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| Overall | ✓ | ✓ | ✓ | ✓ | — | Always included for agreement |
| Task | ✓ | ✓ | ✓ | ✓ | — | `--breakdown task` |
| Grade | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown grade` |
| Region | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown region` |
| Grade × task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown grade-task` |
| Region × task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown region-task` |

**Coverage example.** Five children each read two passages. [Annotator A](../README.md#21-transcript-labels) transcribes all ten recordings. Annotator B misses one recording for each of two children. Overall A vs B WER uses **8/10 items** from **5/5 children**. [`results.json`](results.md#2-read-a-score) includes coverage for every score, including those shown in charts.

## 2. Choose breakdowns

Repeat `--breakdown` to combine views. Use `--metric` to select measures.

```sh
# Overall and task agreement
uv run iar.py mock --breakdown task

# Mean WCPM by grade and region
uv run iar.py mock --metric wcpm --breakdown grade --breakdown region
```

By default, the report shows a score for a [grade or region](../src/preprocessing/README.md#2-child-metadata) only if at least **five children** contribute to that score. When you split the group by task, the minimum applies separately to each task.

For example, six children in grade 3 have both A and B transcripts for the passage task. Only four have recorded reading times. The report shows **A vs B WER** for that task in grade 3 and skips **WCPM**.

Use `--min-children` to change the minimum. The lowest allowed value is two.
