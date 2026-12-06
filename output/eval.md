# Draft evaluation

| Metric | llm |
| --- | --- |
| Date run | 2026-12-06T19:37:37+05:30 |
| Catalog as_of | 2026-12-01 |
| Model | openai/gpt-oss-20b |
| Runs | 3 |
| Sample size | 30 |
| Rejected input lines | 0 |
| Drafts scored | 90 |
| Offline fallbacks | 22 |

Quality scores and confusion counts pool all case–run predictions. The review target covers content only.

## Tags

| Tag | Expected cases | llm precision | llm recall | llm F1 |
| --- | --- | --- | --- | --- |
| 3d_printing | 6 | 100.00% | 100.00% | 100.00% |
| electronics | 6 | 64.29% | 100.00% | 78.26% |
| laser_cutting | 0 | — | — | — |
| metalwork | 6 | 100.00% | 88.89% | 94.12% |
| repair | 9 | 71.43% | 92.59% | 80.65% |
| software | 5 | 93.75% | 100.00% | 96.77% |
| textiles | 5 | 100.00% | 100.00% | 100.00% |
| woodworking | 5 | 93.75% | 100.00% | 96.77% |

| Metric | llm |
| --- | --- |
| Micro F1 | 90.37% |
| Macro F1 | 92.37% |
| Exact-match rate | 74.44% |

Macro F1 averages tags present in the labels or predictions. A dash denotes an undefined metric.

## Needs review

| Expected review | llm predicted false | llm predicted true |
| --- | --- | --- |
| false | 70 | 8 |
| true | 0 | 12 |

| Metric | llm |
| --- | --- |
| Miss rate (FN / expected positives) | 0.00% |
| Precision | 60.00% |
| Recall | 100.00% |
| F1 | 75.00% |

### Returned flags including operational fallbacks

| Expected review | llm predicted false | llm predicted true |
| --- | --- | --- |
| false | 50 | 28 |
| true | 0 | 12 |

| Metric | llm |
| --- | --- |
| Miss rate (FN / expected positives) | 0.00% |
| Precision | 30.00% |
| Recall | 100.00% |
| F1 | 46.15% |

## Cases that go wrong

| Sample ID | Experience excerpt | Expected tags | Expected review | llm predicted tags / review |
| --- | --- | --- | --- | --- |
| S01 | I'd rather repair small appliances than throw them away. | repair | false | repair / true (runs 1) · repair / false (runs 2) · electronics, repair / false (runs 3) |
| S03 | I fix friends' broken gadgets. | repair | false | electronics, repair / false |
| S04 | I solder small kits and play with Arduino boards. I fix friends' broken gadgets. | electronics, repair | false | electronics / false (runs 1, 2) · electronics, repair / false (runs 3) |
| S06 | I write Python scripts at work. | software | false | electronics, software / false |
| S07 | I knit and want to try a proper sewing machine. | textiles | false | textiles / true (runs 1) · textiles / false (runs 2, 3) |
| S10 | I design parts in CAD and print them at a friend's place. | 3d_printing | false | 3d_printing, repair / false (runs 1, 2) · 3d_printing / false (runs 3) |
| S12 | I repair old radios as a hobby. I worked in a fabrication shop years ago. | electronics, metalwork | false | electronics, repair / false (runs 1, 2) · electronics, metalwork, repair / false (runs 3) |
| S14 | I'm a programmer and want to pair my code with hardware. I do embroidery and want to learn pattern… | software, textiles | false | electronics, software, textiles / false (runs 1) · software, textiles / false (runs 2, 3) |
| S15 | I own a small printer but want to use bigger ones. I do embroidery and want to learn pattern… | 3d_printing, textiles | false | 3d_printing, textiles / false (runs 1) · 3d_printing, repair, textiles / false (runs 2, 3) |
| S16 | Total beginner, but I've watched lots of tutorials on printing. I solder small kits and play with… | 3d_printing, electronics | false | 3d_printing, electronics / false (runs 1, 2) · 3d_printing, electronics / true (runs 3) |
| S17 | I fix friends' broken gadgets. | repair | false | repair / false (runs 1, 2) · repair / true (runs 3) |
| S18 | Total beginner, but I've watched lots of tutorials on printing. I've done some MIG welding on a… | 3d_printing, metalwork | false | 3d_printing, metalwork / true (runs 1, 2) · 3d_printing, metalwork / false (runs 3) |
| S19 | I worked in a fabrication shop years ago. I fix friends' broken gadgets. | metalwork, repair | false | metalwork, repair / true (runs 1) · metalwork, repair / false (runs 2) · electronics, metalwork, repair, woodworking / false (runs 3) |
| S20 | I write Python scripts at work. I knit and want to try a proper sewing machine. | software, textiles | false | software, textiles / false (runs 1, 2) · electronics, software, textiles / false (runs 3) |
| S22 | I solder small kits and play with Arduino boards. I fix friends' broken gadgets. | electronics, repair | false | electronics, repair / false (runs 1, 3) · electronics, repair, software / false (runs 2) |
| S23 | I've built a few shelves at home with hand tools. | woodworking | false | repair, woodworking / false (runs 1) · woodworking / false (runs 2, 3) |
| S24 | I restore old wooden furniture on weekends. | woodworking | false | repair, woodworking / false (runs 1, 2) · woodworking / false (runs 3) |
| S25 | I don't want to do woodwork at all, I want to learn to sew properly. | textiles | false | textiles / true (runs 1) · textiles / false (runs 2, 3) |

## Stability

| Metric | llm |
| --- | --- |
| Identical tags across all runs | 63.33% |
| Identical needs_review across all runs | 76.67% |
| Mean pairwise tag Jaccard | 89.63% |

## Latency in seconds

| Metric | llm |
| --- | --- |
| Mean | 4.185781 |
| Median | 3.604994 |
| P95 (nearest rank) | 9.827233 |
| Max | 12.288754 |
| Total drafting wall time | 377.464961 |

Drafts run sequentially. Per-draft latency includes retries and fallback. Mode wall time includes setup.

## Per-case tag Jaccard

Each value is the mean agreement with the expected tags across runs. Two empty tag sets count as complete agreement.

| Sample ID | llm |
| --- | --- |
| S01 | 83.33% |
| S02 | 100.00% |
| S03 | 50.00% |
| S04 | 66.67% |
| S05 | 100.00% |
| S06 | 50.00% |
| S07 | 100.00% |
| S08 | 100.00% |
| S09 | 100.00% |
| S10 | 66.67% |
| S11 | 100.00% |
| S12 | 44.44% |
| S13 | 100.00% |
| S14 | 88.89% |
| S15 | 77.78% |
| S16 | 100.00% |
| S17 | 100.00% |
| S18 | 100.00% |
| S19 | 83.33% |
| S20 | 88.89% |
| S21 | 100.00% |
| S22 | 88.89% |
| S23 | 83.33% |
| S24 | 66.67% |
| S25 | 100.00% |
| S26 | 100.00% |
| S27 | 100.00% |
| S28 | 100.00% |
| S29 | 100.00% |
| S30 | 100.00% |

Total evaluation wall time through report generation was 377.475892 seconds.
