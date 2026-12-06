# Draft evaluation

| Metric | llm |
| --- | --- |
| Date run | 2026-12-06T18:27:49+05:30 |
| Catalog as_of | 2026-12-01 |
| Model | unconfigured |
| Runs | 3 |
| Sample size | 30 |
| Rejected input lines | 0 |
| Drafts scored | 90 |
| Offline fallbacks | 90 |

Quality scores and confusion counts pool all case–run predictions. The review target covers content only.

## Tags

| Tag | Expected cases | llm precision | llm recall | llm F1 |
| --- | --- | --- | --- | --- |
| 3d_printing | 6 | 100.00% | 100.00% | 100.00% |
| electronics | 6 | 100.00% | 100.00% | 100.00% |
| laser_cutting | 0 | — | — | — |
| metalwork | 6 | 100.00% | 100.00% | 100.00% |
| repair | 9 | 90.00% | 100.00% | 94.74% |
| software | 5 | 100.00% | 100.00% | 100.00% |
| textiles | 5 | 100.00% | 100.00% | 100.00% |
| woodworking | 5 | 100.00% | 100.00% | 100.00% |

| Metric | llm |
| --- | --- |
| Micro F1 | 98.82% |
| Macro F1 | 99.25% |
| Exact-match rate | 96.67% |

Macro F1 averages tags present in the labels or predictions. A dash denotes an undefined metric.

## Needs review

| Expected review | llm predicted false | llm predicted true |
| --- | --- | --- |
| false | 78 | 0 |
| true | 0 | 12 |

| Metric | llm |
| --- | --- |
| Miss rate (FN / expected positives) | 0.00% |
| Precision | 100.00% |
| Recall | 100.00% |
| F1 | 100.00% |

### Returned flags including operational fallbacks

| Expected review | llm predicted false | llm predicted true |
| --- | --- | --- |
| false | 0 | 78 |
| true | 0 | 12 |

| Metric | llm |
| --- | --- |
| Miss rate (FN / expected positives) | 0.00% |
| Precision | 13.33% |
| Recall | 100.00% |
| F1 | 23.53% |

## Cases that go wrong

| Sample ID | Experience excerpt | Expected tags | Expected review | llm predicted tags / review |
| --- | --- | --- | --- | --- |
| S12 | I repair old radios as a hobby. I worked in a fabrication shop years ago. | electronics, metalwork | false | electronics, metalwork, repair / false |

## Stability

| Metric | llm |
| --- | --- |
| Identical tags across all runs | 100.00% |
| Identical needs_review across all runs | 100.00% |
| Mean pairwise tag Jaccard | 100.00% |

## Latency in seconds

| Metric | llm |
| --- | --- |
| Mean | 0.000163 |
| Median | 0.000153 |
| P95 (nearest rank) | 0.000241 |
| Max | 0.000424 |
| Total drafting wall time | 0.513485 |

Drafts run sequentially. Per-draft latency includes retries and fallback. Mode wall time includes setup.

## Per-case tag Jaccard

Each value is the mean agreement with the expected tags across runs. Two empty tag sets count as complete agreement.

| Sample ID | llm |
| --- | --- |
| S01 | 100.00% |
| S02 | 100.00% |
| S03 | 100.00% |
| S04 | 100.00% |
| S05 | 100.00% |
| S06 | 100.00% |
| S07 | 100.00% |
| S08 | 100.00% |
| S09 | 100.00% |
| S10 | 100.00% |
| S11 | 100.00% |
| S12 | 66.67% |
| S13 | 100.00% |
| S14 | 100.00% |
| S15 | 100.00% |
| S16 | 100.00% |
| S17 | 100.00% |
| S18 | 100.00% |
| S19 | 100.00% |
| S20 | 100.00% |
| S21 | 100.00% |
| S22 | 100.00% |
| S23 | 100.00% |
| S24 | 100.00% |
| S25 | 100.00% |
| S26 | 100.00% |
| S27 | 100.00% |
| S28 | 100.00% |
| S29 | 100.00% |
| S30 | 100.00% |

Total evaluation wall time through report generation was 0.530316 seconds.
