# When a leaked ranking and a valid ranking give the same score

## Abstract

We changed the location of one feature ranking step in a paired leave-one-donor-out analysis of two public RNA sequencing studies. On original labels, both pipelines ordered all four pairs correctly in each study. Across all 16 within-donor label assignments at 100 features, using test labels for ranking raised mean accuracy from 50% to 87.5% in GSE107011 and left it at 50% in GSE60424. In the latter study the gain was 31.25 percentage points at ten features. A null difference at one feature budget can coexist with a known implementation error. These measurements describe two finite matrices.

## Design and provenance

This extension asks whether a known violation is visible in a paired metric. The [local plan](docs/MATCHED_PLAN.md) preceded these scores. The original GSE107011 reports were available during design. The plan's SHA-256 over LF text was recorded during preflight as `655849168c7f84a9602639c59a5c73f6b59ec287307f197b8806cbd87c2d0e8e`. This provides a content identifier without externally certifying timing. The legacy multiclass reports in reports/reference address a different task.

We separately acquired two GEO series matrices and their processed expression tables. Selection used metadata before scoring. Each retained donor contributes one pair of columns, hence one independent grouping unit assumed per unique donor code. No library is its own donor. We checked distinct sample keys and one-to-one pairing within each series. The records cannot establish genetic independence or rule out shared individuals across accessions. We make no joint estimate.

| Study | Grouping and inclusion | Matrix rows | Units |
|---|---|---:|---|
| [GSE107011](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE107011) | Four healthy title prefixes in the sorted-cell panel, consistent with the four people described in the series design. Match description keys after removing the replicate suffix. Retain natural killer and naïve B labels. | 58,311 | 4 pairs, 8 TPM columns |
| [GSE60424](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE60424) | Restrict to Healthy Control and group by deposited donorid. Match library titles to columns. Retain NK and B-cells. | 50,045 | 4 pairs, 8 normalized count columns |

The B categories differ in specificity. Processing, collection and matrix dimensions also differ. The second analysis repeats the statistical design with a different contrast. Neither source supplies independent validation of a model fitted on the other. Input URLs and SHA-256 digests appear in [the acquisition script](matched.py) and [the original manifest](data/sources.json). We reuse deposited normalization, which may reflect other samples. The audit isolates the additional effect of supervised ranking.

## Estimand

Given one sample of each class from a held person, can a linear score place the NK sample higher? The task assumes the pair composition is known. For each row transform each value x to log₂(1+x), then form the paired difference d = NK − B. Apply the assigned sign to each donor difference before splitting. For held donor i, compute w as the mean of all remaining signed differences. The valid selector retains the k largest absolute entries of w. The deliberately invalid selector uses the absolute full-subset mean including i for ranking only. Stable sorting gives earlier rows priority on ties. Both pipelines use the same training weights w. Compute the restricted dot product of w with the held signed difference. Positive, zero and negative margins earn 1, ½ and 0 respectively.

We average these credits within run and subtract valid accuracy from invalid accuracy. The primary statistic averages this paired difference over all 16 sign assignments including the observed assignment. Under uniform flips the valid mean is exactly ½ by construction. Keeping training signs fixed and reversing only the held sign negates the valid margin. The two credits sum to one even on a tie. A ranking that depends on the held sign can break this symmetry. Simultaneously reversing every sign leaves both scores invariant, so at most eight distinct accuracy pairs occur with four donors. These assignments define a stress test. They do not establish exchangeability of measured cell types.

## Results

Each table entry is the mean gain in percentage points over the matched valid pipeline. Every row uses the same preselected budgets. The observed labels gave 100% for both procedures in every setting, leaving zero room for an increase.

| Source and control | Donors | Runs × folds per run | 10 | 100 (primary budget) | 1,000 |
|---|---:|---:|---:|---:|---:|
| GSE107011 swaps | 4 | 16 × 4 | 37.50 | 37.50 | 37.50 |
| GSE60424 swaps | 4 | 16 × 4 | 31.25 | 0.00 | 0.00 |
| GSE107011 swaps | 3 | 32 × 3 | 25.00 | 25.00 | 25.00 |
| GSE60424 swaps | 3 | 32 × 3 | 25.00 | 22.92 | 22.92 |
| Simulated noise | 4 | 256 × 4 | 49.61 | 47.46 | 51.56 |
| Simulated noise | 3 | 256 × 3 | 51.30 | 48.18 | 49.48 |

At four donors and 100 rows, credits totaled 32 versus 56 of 64 under swaps in GSE107011 and 32 versus 32 in GSE60424. In GSE60424 the two run accuracies agreed in every assignment. Dropping one donor at a time and enumerating all eight assignments per triple yielded 48 versus 70 of 96 in GSE60424. The change in donor count also changes training size and the distribution of assignments. These results cannot isolate a general sample-size effect.

The central 95% empirical intervals for four-donor run differences at 100 rows were [0, 100] percentage points for GSE107011 and [0, 0] for GSE60424. Both three-donor intervals were [0, 66.67]. These inverse empirical CDF limits describe variation over the enumerated design. With 16 assignments they coincide with the extrema. Repeated folds share people and training sets. Four observed pair decisions per study give 25-point steps and no reliable estimate of population uncertainty. We report no population confidence interval or inferential test.

### Separate simulation

Each of 256 independent Gaussian matrices supplied four rows of 20,000 independent standard normal differences. We reused the first three rows for the smaller setting and shared each matrix across budgets. With four rows and 100 selected coordinates, valid ordering earned 538/1,024 and invalid ordering 1,024/1,024. The run difference interval was [0, 100] percentage points. This intentionally unstructured control tests sensitivity to selection among many coordinates. It omits the dependence and scales found in the deposited tables.

## Interpretation

The same scoring rule can conceal the leak under original labels and reveal it under randomized labels. Even the complete sign enumeration failed to distinguish the procedures in the second primary comparison. Its ten-feature result illustrates the risk of reporting only a favorable budget. A code-level check of which labels enter ranking remains necessary. The synthetic result provides no estimate of the bias in another study. These runs concern paired ordering on the retained data alone.

## Reproduction and evidence

From the project root in an isolated Python 3.12 environment run the following. The first two commands enable an offline recount after installation. The third downloads public files into a local cache on first use. Use an empty output directory for a fresh replay.

```sh
python -m pip install numpy==2.3.3 pytest==8.4.2
python -m pytest -q tests/test_matched.py
python matched.py data/raw/matched artifacts/replay
git diff --no-index reports/audit/summary.csv artifacts/replay/summary.csv
```

[Fold margins](reports/audit/folds.csv) permit an independent [summary](reports/audit/summary.csv) recount without sample metadata. Subset digits index donors in lexical order within each study. The held column gives the zero-based position within the subset. The run column indexes sign assignments in lexicographic product order (+ then −, last donor changes fastest). For noise, run indexes sequential draws with seed 60424. Observed run zero duplicates the all-positive assignment and is reported separately. The offline test counts every expected fold, verifies sign symmetries and recomputes intervals from margins. Small floating-point differences may occur across machines. The original notebook and reports remain a separate historical record.

## Data references

- Monaco and colleagues. [GSE107011 study publication](https://pubmed.ncbi.nlm.nih.gov/30726743/). Deposited TPM and phenotype records.
- Speake, Linsley, Whalen and colleagues, GEO contributors. [GSE60424 linked study](https://pubmed.ncbi.nlm.nih.gov/25314013/). Deposited normalized counts and library annotations.

## Change record

The matched audit adds a second source, a prospective comparison, exact within-pair controls, separate simulations, fold-level evidence and an offline recount. Cite this analysis by manuscript title and repository revision alongside both source studies.
