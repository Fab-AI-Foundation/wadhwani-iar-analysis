# WER and MER

## 1. Counting edits

For [A vs B](../README.md#21-transcript-labels), each transcript takes a turn as the scoring reference. Against REF, the corrected transcript stays fixed. Read the **edit marks** from left to right.

| Symbol | Reference | Transcript | What happened | Edit marks |
| --- | --- | --- | --- | --- |
| **C** (correct match) | _the red fox_ | _the red fox_ | All three words match. | `CCC` |
| **S** (substitution) | _the **red** fox_ | _the **blue** fox_ | _blue_ replaces _red_. | `CSC` |
| **D** (deletion) | _the **red** fox_ | _the fox_ | _red_ is missing. | `CDC` |
| **I** (insertion) | _the red fox_ | _the **very** red fox_ | _very_ is extra. | `CICC` |

For “_the red fox_”, the reference length is $N=3$ words. Insertions such as “_very_” add edits without increasing $N$, so **WER and MER can exceed 100%**.

### 1.1 Text cleaning and missing data

The [scorer](../src/wadhwani_iar_analysis/original_code/wer_mer/text.py) lowercases transcripts and prompts, replaces most punctuation with spaces and preserves accents. Straight and curly apostrophes count as different characters.

| Input | How it affects scoring |
| --- | --- |
| Blank transcript | The scorer skips the item for any [comparison](../README.md#33-choose-comparison-pairs) that needs that transcript. If B is blank, use `--comparison reference --annotator a` to include an item with A and REF. |
| Missing [CAN](../README.md#21-transcript-labels) | WER uses the pair. MER skips it. |
| `<empty>` | The scorer keeps the item. WER counts zero words for that transcript. For MER, that transcript gets a `D` mark for each word in CAN. |

## 2. Word error rate (WER)

Count word edits between two transcripts. $N$ is the number of reference words.

$$
\text{WER}=\frac{S+D+I}{N}\times100\%
$$

Pooled WER divides total edits by total reference words. If every item has reference words, this is a **weighted average** of [item WERs](#21-wer-example). Each item $i$ is weighted by its reference word count $N_i$.

### 2.1 WER example

```sh
uv run iar.py batch-001 --metric wer --comparison independent
```

**Per item.** Use A and B from the [sample CSV in the README](../README.md#221-sample-csv). For **combined WER**, add the edits from both directions and divide by the combined reference word count.

| Item | A | B | A as reference | B as reference | Combined WER |
| --- | --- | --- | ---: | ---: | ---: |
| rec01 | _the blue fox_ | _the green fox_ | 1/3 | 1/3 | 2/6 ≈ 33.33% |
| rec02 | _the red fox_ | _the fox_ | 1/3 | 1/2 | 2/5 = 40.00% |
| rec03 | _the fox_ | _the fox_ | 0/2 | 0/2 | 0/4 = 0.00% |
| **Pooled** | — | — | (1+1+0)/(3+3+2) | (1+1+0)/(3+2+2) | (2+2+0)/(6+5+4) ≈ **26.67%** |

**Pooled WER.** For `rec01`–`rec03`, the weights are **(3, 3, 2)** with A as reference, **(3, 2, 2)** with B as reference and **(6, 5, 4)** for combined WER.

$$
\text{Pooled WER}=\frac{\sum_i N_i \times \text{WER}_i}{\sum_i N_i}
$$

Insertions from empty references still count in pooled WER. If the total reference word count is zero, WER is undefined.

## 3. Mistake error rate (MER)

MER uses the WER formula to compare sequences of **edit marks** (`C`, `S`, `D`, `I`). $N$ is the number of marks in the reference sequence.

### 3.1 MER example

```sh
uv run iar.py batch-001 --metric mer --comparison independent
```

**Per item.** Compare each transcript with the [prompt (CAN)](../README.md#21-transcript-labels) in its own row to get its edit marks. In this example, all three prompts are “_the red fox_”. For **combined MER**, add the edits from both directions and divide by the combined reference mark count.

| Item | A’s edit marks | B’s edit marks | A as reference | B as reference | Combined MER |
| --- | --- | --- | ---: | ---: | ---: |
| rec01 | `CSC` | `CSC` | 0/3 | 0/3 | 0/6 = 0.00% |
| rec02 | `CCC` | `CDC` | 1/3 | 1/3 | 2/6 ≈ 33.33% |
| rec03 | `CDC` | `CDC` | 0/3 | 0/3 | 0/6 = 0.00% |
| **Pooled** | — | — | (0+1+0)/(3+3+3) | (0+1+0)/(3+3+3) | (0+2+0)/(6+6+6) ≈ **11.11%** |

On `rec02`, the middle edit mark differs (`C` vs `D`). This counts as **one substitution in each direction**.

**Pooled MER.** Weight each [item’s MER](#31-mer-example) by the number of edit marks in its reference ($N_i$). For `rec01`–`rec03`, the weights are **(3, 3, 3)** with A as reference, **(3, 3, 3)** with B as reference and **(6, 6, 6)** for combined MER.

$$
\text{Pooled MER}=\frac{\sum_i N_i \times \text{MER}_i}{\sum_i N_i}
$$
