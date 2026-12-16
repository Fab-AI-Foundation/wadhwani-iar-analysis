# WER and MER

## Counting edits

Compare each transcript with the reference. Read the **edit marks** from left to right.

| Symbol | Reference | Transcript | What happened | Edit marks |
| --- | --- | --- | --- | --- |
| **C** (correct match) | _the red fox_ | _the red fox_ | All three words match. | `CCC` |
| **S** (substitution) | _the **red** fox_ | _the **blue** fox_ | “blue” replaces “red”. | `CSC` |
| **D** (deletion) | _the **red** fox_ | _the fox_ | “red” is missing. | `CDC` |
| **I** (insertion) | _the red fox_ | _the **very** red fox_ | “very” is extra. | `CICC` |

$N$ is the reference length, i.e."_the red fox_" = 3 words = $N$. The extra word “very” adds an insertion ($I$) but leaves $N$ unchanged.

## Word error rate (WER)

Count word edits between two transcripts. $N$ is the number of reference words.

$$
\text{WER}=\frac{S+D+I}{N}\times100\%
$$

Pooled WER is a **weighted average** of [item WERs](#wer-example). The weight $N_i$ is the number of reference words in item $i$.

### WER example

```sh
uv run iar.py batch-001 --metric wer --comparison independent
```

**Per item.** Use A and B from the [sample CSV](../README.md#transcripts). Divide edits by reference words in each direction, then average the two rates.

| Item | A | B | A as reference | B as reference | Mean WER |
| --- | --- | --- | ---: | ---: | ---: |
| rec01 | _the blue fox_ | _the green fox_ | 1/3 | 1/3 | 33.33% |
| rec02 | _the red fox_ | _the fox_ | 1/3 | 1/2 | 41.67% |
| rec03 | _the fox_ | _the fox_ | 0/2 | 0/2 | 0.00% |
| **Pooled** | — | — | (1+1+0)/(3+3+2) | (1+1+0)/(3+2+2) | **26.79%** |

**Pooled WER.** For `rec01`–`rec03`, the weights are **(3, 3, 2)** with A as reference, **(3, 2, 2)** with B as reference and **(6, 5, 4)** for the **Mean WER** column when using the combined word counts (A + B).

$$
\text{Pooled WER}=\frac{\sum_i N_i \times \text{WER}_i}{\sum_i N_i}
$$

Weighting the item means by A + B gives **27.22%**. The report averages the two pooled rates, giving **26.79%**.

## Mistake error rate (MER)

Use the WER formula to compare sequences of **edit marks** (`C`, `S`, `D`, `I`). $N$ is the number of edit marks in the reference.

### MER example

```sh
uv run iar.py batch-001 --metric mer --comparison independent
```

**Per item.** Align each transcript to the [canonical text (CAN)](../README.md#transcript-labels), _the red fox_. Compare the two sequences of edit marks. Here, both directions give the same rate per item.

| Item | A’s edit marks | B’s edit marks | Comparison | Mean MER |
| --- | --- | --- | --- | ---: |
| rec01 | `CSC` | `CSC` | Both replace “red”. | 0/3 = 0.00% |
| rec02 | `CCC` | `CDC` | Only B omits “red”. | 1/3 ≈ 33.33% |
| rec03 | `CDC` | `CDC` | Both omit “red”. | 0/3 = 0.00% |
| **Pooled** | — | — | — | (0+1+0)/(3+3+3) ≈ **11.11%** |

On `rec02`, changing the middle edit mark from `C` to `D` counts as **one substitution**.

**Pooled MER.** Weight each [item’s MER](#mer-example) by the number of edit marks in its reference ($N_i$). For `rec01`–`rec03`, the weights are **(3, 3, 3)** for A as reference, B as reference and **mean MER**.

$$
\text{Pooled MER}=\frac{\sum_i N_i \times \text{MER}_i}{\sum_i N_i}
$$

<details>
<summary>Scoring details</summary>

- **Pooling item means.** If both columns have the same weights, apply them directly to the item means. Otherwise, pool each column first, then average the two rates before rounding.
- **Corrected transcript (REF).** With [REF](../README.md#transcript-labels) fixed, the weights for `rec01`–`rec03` are **(3, 3, 2)** for A vs REF, B vs REF and their mean. A matches all eight words and B differs twice. Mean WER = (0% + 25%) / 2 = **12.50%**.
- **Missing data.** Use the same items for both directions. WER requires both transcripts in the pair. MER also requires CAN. `<empty>` counts as zero spoken words.
- **Edit rates.** Divide each count (C, S, D or I) by $N$ and multiply by 100. Insertions can push the error rate above 100%. The weighted formulas require $N>0$ for each item. If $N=0$, the item rate in that direction is undefined. Its insertions still count towards the pooled rate. A zero pooled denominator makes that rate and its mean undefined.
- **Text cleaning.** The scorer applies Unicode NFC, lowercases text, replaces most punctuation with spaces and splits on whitespace. It preserves combining marks and distinguishes straight and curly apostrophes.
- **Alignment.** The [MER aligner](../src/wadhwani_iar_analysis/original_code/wer_mer/dp_align.py) minimises $4S+3D+3I$. Each edit counts once in the reported rate.

</details>
