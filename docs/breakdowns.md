# Breakdowns

## 1. Default run

```sh
uv run iar.py batch-001
```

The default (`--breakdown all`) includes every available view.

| View | [WER](measure-wer-mer.md) | [MER](measure-wer-mer.md) | [Transcript α](measure-alpha.md) | [Word-correctness α](measure-alpha.md) (experimental) | [WCPM](measure-wcpm.md) | Selection |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| Overall | ✓ | ✓ | ✓ | ✓ | — | Always included for agreement |
| Task | ✓ | ✓ | ✓ | ✓ | — | `--breakdown task` |
| Grade | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown grade` |
| Region | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown region` |
| Grade × task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown grade-task` |
| Region × task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown region-task` |

The report skips a task, grade or region breakdown if any required field has fewer than two distinct labels.

**Example.** Five children each read two passages. [Annotator A](../README.md#21-transcript-labels) transcribes all ten recordings. Annotator B misses the second passage for two children. For the A vs B score with `task_type = passage`, the report shows **Items used** = `8/10` and **Children included** = `5/5`.

## 2. Choose breakdowns

Repeat `--breakdown` to combine views. Use `--metric` to select measures.

```sh
# Overall and task agreement
uv run iar.py batch-001 --breakdown task

# Mean WCPM by grade and region
uv run iar.py mock --metric wcpm --breakdown grade --breakdown region
```

[Grade and region](../src/preprocessing/README.md#2-child-metadata) scores require five children by default. Use `--min-children` to change the minimum (at least two).
