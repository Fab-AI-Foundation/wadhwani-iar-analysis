# Breakdowns

## Default run

```sh
uv run iar.py batch-001
```

The default (`--breakdown all`) includes every available view.

| View | [WER](measure-wer-mer.md) | [MER](measure-wer-mer.md) | [Transcript α](measure-alpha.md) | [Word-correctness α](measure-alpha.md) (experimental) | [WCPM](measure-wcpm.md) | Selection |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| Overall | ✓ | ✓ | ✓ | ✓ | ✓ | Always included |
| Task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown task` |
| Child | — | — | — | — | ✓ | `--breakdown child` |
| Child × task | — | — | — | — | ✓ | `--breakdown child-task` |
| Grade | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown grade` |
| Region | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown region` |
| Grade × task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown grade-task` |
| Region × task | ✓ | ✓ | ✓ | ✓ | ✓ | `--breakdown region-task` |

**Mean WCPM** gives each child equal weight, separately for [A, B and REF](../README.md#transcript-labels). The overall mean uses all eligible recordings. Each group mean uses only recordings in that group.

The report skips a task, grade or region breakdown if any required field has fewer than two distinct labels.

The report lists **Items used** and **Children included** alongside each breakdown score. For example, in the passage reading subtask, five children each read two passages. Annotator A transcribes all ten recordings. Annotator B misses the second passage for two children. For the A vs B score with `task_type = passage`, the report shows **Items used** = `8/10` and **Children included** = `5/5`.

## Choose breakdowns

Repeat `--breakdown` to combine views. Use `--metric` to select measures.

```sh
# Overall and task scores only
uv run iar.py batch-001 --breakdown task

# WCPM by child and grade
uv run iar.py batch-001 --metric wcpm --breakdown child --breakdown grade --min-children 2
```

[Grade and region](../src/preprocessing/README.md#child-metadata) scores require five children by default. Use `--min-children` to change the minimum (at least two).
