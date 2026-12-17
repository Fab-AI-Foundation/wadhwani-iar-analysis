# Krippendorff’s alpha (α)

## 1. Measuring disagreement

α measures agreement after accounting for chance.

Transcript α and word-correctness α each require at least two items with [paired transcripts](measure-wer-mer.md#11-text-cleaning-and-missing-data). Word-correctness α also requires the [prompt (CAN)](../README.md#21-transcript-labels) for each item.

The independent comparison uses **six transcripts** from [A and B](../README.md#21-transcript-labels) across the [three sample recordings](../README.md#221-sample-csv). Identical transcripts count separately.

| Symbol | Meaning | Example from the sample CSV |
| --- | --- | --- |
| $n_{\min}$ | Fewest edits needed to make sequences $x$ and $y$ identical. | On `rec01`, _the blue fox_ and _the green fox_ differ by one substitution, so $n_{\min}=1$. |
| $d(x,y)$ | Distance between $x$ and $y$ on a scale from 0 to 1. | On `rec01`, one edit across three words gives $d=1/3$. |
| $D_o$ | **Observed disagreement.** Mean distance between the two entries in each row. | Comparing A with B on `rec01`, `rec02` and `rec03` gives [**3 pairs**](#211-observed-pairs-by-item). |
| $D_e$ | **Expected disagreement.** Mean distance across all possible pairs of entries, counting each pair once. | The six transcripts give [**15 pairs**](#212-all-pairs-for-expected-disagreement). |

**Distance for one pair.** Each substitution, deletion or insertion counts as one edit. Measure the length of each sequence in words for transcript α or in [edit marks](measure-wer-mer.md#1-counting-edits) for word-correctness α.

$$
d(x,y)=\frac{n_{\min}}{\max(\text{length}(x),\text{length}(y))}
$$

Two `<empty>` transcripts have distance 0.

On `rec02`, $x$ is “_the red fox_” (3 words) and $y$ is “_the fox_” (2 words). In either direction, $n_{\min}=1$. The denominator is the larger word count, $\max(3,2)=3$.

$$
d(x,y)=d(y,x)=\frac{1}{\max(3,2)}=\frac{1}{3}
$$

## 2. Transcript α

$$
\alpha=1-\frac{D_o}{D_e}
$$

If $D_e=0$, α is undefined. For each α measure, the report averages A vs [REF](../README.md#21-transcript-labels) and B vs REF only when both scores are defined.

### 2.1 Transcript α example

```sh
uv run iar.py batch-001 --metric transcript-alpha --comparison independent
```

#### 2.1.1 Observed pairs by item

| Item | A | B | Difference | Distance |
| --- | --- | --- | --- | ---: |
| rec01 | _the blue fox_ | _the green fox_ | One substitution (_blue_ vs _green_) | 1/3 |
| rec02 | _the red fox_ | _the fox_ | One insertion or deletion (_red_) | 1/3 |
| rec03 | _the fox_ | _the fox_ | None | 0 |

#### 2.1.2 All pairs for expected disagreement

The first three rows repeat the [observed pairs](#211-observed-pairs-by-item). The other 12 compare different recordings. Each pair counts once.

| Pair | Transcript $x$ | Transcript $y$ | Difference | Distance |
| --- | --- | --- | --- | ---: |
| A `rec01` vs B `rec01` | _the blue fox_ | _the green fox_ | Substitution | 1/3 |
| A `rec02` vs B `rec02` | _the red fox_ | _the fox_ | Insertion or deletion | 1/3 |
| A `rec03` vs B `rec03` | _the fox_ | _the fox_ | None | 0 |
| A `rec01` vs A `rec02` | _the blue fox_ | _the red fox_ | Substitution | 1/3 |
| A `rec01` vs B `rec02` | _the blue fox_ | _the fox_ | Insertion or deletion | 1/3 |
| B `rec01` vs A `rec02` | _the green fox_ | _the red fox_ | Substitution | 1/3 |
| B `rec01` vs B `rec02` | _the green fox_ | _the fox_ | Insertion or deletion | 1/3 |
| A `rec01` vs A `rec03` | _the blue fox_ | _the fox_ | Insertion or deletion | 1/3 |
| A `rec01` vs B `rec03` | _the blue fox_ | _the fox_ | Insertion or deletion | 1/3 |
| B `rec01` vs A `rec03` | _the green fox_ | _the fox_ | Insertion or deletion | 1/3 |
| B `rec01` vs B `rec03` | _the green fox_ | _the fox_ | Insertion or deletion | 1/3 |
| A `rec02` vs A `rec03` | _the red fox_ | _the fox_ | Insertion or deletion | 1/3 |
| A `rec02` vs B `rec03` | _the red fox_ | _the fox_ | Insertion or deletion | 1/3 |
| B `rec02` vs A `rec03` | _the fox_ | _the fox_ | None | 0 |
| B `rec02` vs B `rec03` | _the fox_ | _the fox_ | None | 0 |

#### 2.1.3 Pooled transcript α

| Disagreement | Distances used | Pairs that differ | Mean distance |
| --- | --- | ---: | ---: |
| Observed ($D_o$) | [A vs B on `rec01`, `rec02` and `rec03`](#211-observed-pairs-by-item) | 2 of 3 | (1/3 + 1/3 + 0) / 3 = **2/9** |
| Expected ($D_e$) | [All 15 transcript pairs](#212-all-pairs-for-expected-disagreement) | 12 of 15 | (12 × 1/3 + 3 × 0) / 15 = **12/45** |

$$
\alpha_{\text{transcript}}=1-\frac{2/9}{12/45}=1-\frac{5}{6}\approx 0.1667
$$

Observed disagreement on words is **16.67% lower** than expected by chance.

<a id="comparisons"></a>

## 3. Word-correctness α (experimental)

Word-correctness α uses the same formula as transcript α to measure agreement on [edit marks](measure-wer-mer.md#1-counting-edits).

### 3.1 Word-correctness α example

```sh
uv run iar.py batch-001 --metric correctness-alpha --comparison independent
```

#### 3.1.1 Observed disagreement by item

For each recording, compare A and B separately with the [prompt (CAN)](../README.md#21-transcript-labels) in that row to get their edit marks. Different recordings can have different prompts.

| Item | A’s edit marks | B’s edit marks | Difference | Distance |
| --- | --- | --- | --- | ---: |
| rec01 | `CSC` | `CSC` | Both replace _red_. | 0 |
| rec02 | `CCC` | `CDC` | Only B omits _red_ (one substitution, `C` vs `D`). | 1/3 |
| rec03 | `CDC` | `CDC` | Both omit _red_. | 0 |

#### 3.1.2 Expected disagreement across all pairs

The first three rows repeat the [observed pairs](#311-observed-disagreement-by-item). The other 12 compare different recordings. In the [sample CSV](../README.md#221-sample-csv), all three recordings share the prompt “_the red fox_”, so all 15 distances come directly from the edit marks.

| Pair | Edit marks $x$ | Edit marks $y$ | Difference | Distance |
| --- | --- | --- | --- | ---: |
| A `rec01` vs B `rec01` | `CSC` | `CSC` | None | 0 |
| A `rec02` vs B `rec02` | `CCC` | `CDC` | Substitution (`C` vs `D`) | 1/3 |
| A `rec03` vs B `rec03` | `CDC` | `CDC` | None | 0 |
| A `rec01` vs A `rec02` | `CSC` | `CCC` | Substitution (`S` vs `C`) | 1/3 |
| A `rec01` vs B `rec02` | `CSC` | `CDC` | Substitution (`S` vs `D`) | 1/3 |
| B `rec01` vs A `rec02` | `CSC` | `CCC` | Substitution (`S` vs `C`) | 1/3 |
| B `rec01` vs B `rec02` | `CSC` | `CDC` | Substitution (`S` vs `D`) | 1/3 |
| A `rec01` vs A `rec03` | `CSC` | `CDC` | Substitution (`S` vs `D`) | 1/3 |
| A `rec01` vs B `rec03` | `CSC` | `CDC` | Substitution (`S` vs `D`) | 1/3 |
| B `rec01` vs A `rec03` | `CSC` | `CDC` | Substitution (`S` vs `D`) | 1/3 |
| B `rec01` vs B `rec03` | `CSC` | `CDC` | Substitution (`S` vs `D`) | 1/3 |
| A `rec02` vs A `rec03` | `CCC` | `CDC` | Substitution (`C` vs `D`) | 1/3 |
| A `rec02` vs B `rec03` | `CCC` | `CDC` | Substitution (`C` vs `D`) | 1/3 |
| B `rec02` vs A `rec03` | `CDC` | `CDC` | None | 0 |
| B `rec02` vs B `rec03` | `CDC` | `CDC` | None | 0 |

#### 3.1.3 Pooled word-correctness α

| Disagreement | Distances used | Pairs that differ | Mean distance |
| --- | --- | ---: | ---: |
| Observed ($D_o$) | [A vs B on `rec01`, `rec02` and `rec03`](#311-observed-disagreement-by-item) | 1 of 3 | (0 + 1/3 + 0) / 3 = **1/9** |
| Expected ($D_e$) | [All 15 pairs of edit mark sequences](#312-expected-disagreement-across-all-pairs) | 11 of 15 | (11 × 1/3 + 4 × 0) / 15 = **11/45** |

$$
\alpha_{\text{correctness}}=1-\frac{1/9}{11/45}=1-\frac{5}{11}\approx 0.5455
$$

Observed disagreement on edit marks is **54.55% lower** than expected by chance.

### 3.2 Why word-correctness α is experimental

Suppose the prompt is “_the red fox_” for `rec02` and “_the brown fox_” for `rec03`. Annotator B transcribes “_the fox_” for both, so the edit marks match exactly (`CDC` vs `CDC`). For expected disagreement ($D_e$), the scorer still assigns this pair the maximum distance of **1** because the [cleaned prompts (CAN)](measure-wer-mer.md#11-text-cleaning-and-missing-data) differ. It can overstate expected disagreement ($D_e$) and inflate word-correctness α even when observed disagreement ($D_o$) stays the same.

| Change from the sample CSV | Observed ($D_o$) | Expected ($D_e$) | Word-correctness α |
| --- | ---: | ---: | ---: |
| None (same prompt for all three recordings) | 1/9 | 11/45 | **0.5455** |
| Only the prompt for `rec03` changes to _the brown fox_ | 1/9 | 29/45 | **0.8276** |
