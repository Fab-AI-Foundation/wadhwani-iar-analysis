# Krippendorff’s alpha (α)

## Measuring disagreement

α measures agreement after accounting for chance. Compare two sequences of words or [edit marks](measure-wer-mer.md#counting-edits).

| Symbol | Meaning | In the [sample CSV](../README.md#transcripts) |
| --- | --- | --- |
| $d(x,y)$ | Normalised edit distance between sequences $x$ and $y$ | One edit across three words gives 1/3. |
| $D_o$ | Observed disagreement. Mean distance between the two sequences for each item. | 3 pairs, one per item. |
| $D_e$ | Expected disagreement. Mean distance across all unordered pairs of pooled sequences, without replacement. | 6 sequences give $6 \times 5 / 2 = 15$ pairs. |

Each substitution ($S$), deletion ($D$) or insertion ($I$) counts as one edit. Divide the minimum number of edits by the length of the longer sequence.

$$
d(x,y)=\frac{\min_{\text{alignments}}(S+D+I)}{\max(\text{length}(x),\text{length}(y))}
$$

## Transcript α

Measure agreement on the normalised words in each transcript.

$$
\alpha=1-\frac{D_o}{D_e}
$$

### Transcript α example

```sh
uv run iar.py batch-001 --metric transcript-alpha --comparison independent
```

**Per item.** Compare [A and B](../README.md#transcript-labels) from the [sample CSV](../README.md#transcripts).

| Item | A | B | Edit from A to B | Distance |
| --- | --- | --- | --- | ---: |
| rec01 | _the blue fox_ | _the green fox_ | Substitute “green” for “blue” | 1/3 |
| rec02 | _the red fox_ | _the fox_ | Delete “red” | 1/3 |
| rec03 | _the fox_ | _the fox_ | None | 0 |

Swapping A and B on `rec02` turns the deletion into an insertion. The distance stays 1/3.

**Pooled transcript α.** The three occurrences of _the fox_ form three identical pairs. Each of the other 12 pairs has distance 1/3.

| Disagreement | Pairs that differ | Mean distance |
| --- | ---: | ---: |
| Observed ($D_o$) | 2 of 3 | (1/3 + 1/3 + 0) / 3 = **2/9** |
| Expected ($D_e$) | 12 of 15 | (12 × 1/3) / 15 = **12/45** |

$$
\alpha_{\text{transcript}}=1-\frac{2/9}{12/45}\approx 0.1667
$$

<a id="comparisons"></a>

## Word-correctness α (experimental)

Use the same formula on **edit marks** (`C` for a match, `S`, `D` or `I` for an edit). For $D_e$, pairs with different `task_type` labels or different normalised [CAN](../README.md#transcript-labels) values have distance 1.

### Word-correctness α example

```sh
uv run iar.py batch-001 --metric correctness-alpha --comparison independent
```

**Per item.** Align each transcript to CAN (_the red fox_) and compare the two sequences of edit marks.

| Item | A’s edit marks | B’s edit marks | Comparison | Distance |
| --- | --- | --- | --- | ---: |
| rec01 | `CSC` | `CSC` | Both replace “red”. | 0 |
| rec02 | `CCC` | `CDC` | Only B omits “red”. | 1/3 |
| rec03 | `CDC` | `CDC` | Both omit “red”. | 0 |

On `rec02`, changing the middle edit mark from `C` to `D` counts as **one substitution**.

**Pooled word-correctness α.** Two `CSC` sequences give one identical pair and three `CDC` sequences give three more. Each of the other 11 pairs has distance 1/3.

| Disagreement | Pairs that differ | Mean distance |
| --- | ---: | ---: |
| Observed ($D_o$) | 1 of 3 | (0 + 1/3 + 0) / 3 = **1/9** |
| Expected ($D_e$) | 11 of 15 | (11 × 1/3) / 15 = **11/45** |

$$
\alpha_{\text{correctness}}=1-\frac{1/9}{11/45}\approx 0.5455
$$

<details>
<summary>Scoring details</summary>

- **Corrected transcript (REF).** Use the same items for A vs [REF](../README.md#transcript-labels) and B vs REF. Report their mean only when both scores are defined.
- **Missing data.** Both measures require at least two items with paired transcripts. Word-correctness α also requires CAN.
- **Empty sequences.** Two empty sequences have distance zero.
- **Undefined α.** If $D_e=0$, α is undefined.

</details>
