# Retrieval Evaluation Verification Report

**Contributor:** Yeabsira Getachew  
**Project:** EduConnect  
**Evaluation scope:** 40 questions across HIST102 and SE101

## 1. Purpose

This report verifies the measured retrieval performance of BM25, semantic
retrieval, and hybrid retrieval using the committed evaluation results.

The source files are:

- `evaluation/results/retrieval_summary.csv`
- `evaluation/results/rrf_ablation_summary.csv`

The report uses the recorded evaluation results rather than estimated
or manually generated measurements.

## 2. Overall Retrieval Results

The following results represent all 40 evaluation questions.

| Retrieval Method | Questions | Precision@5 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| BM25 | 40 | 0.2000 | 0.8875 | 0.6425 |
| Semantic | 40 | 0.1950 | 0.8750 | 0.5796 |
| Hybrid (RRF) | 40 | 0.2050 | 0.9250 | 0.7229 |

### Interpretation

- **BM25:** Achieves a Recall@5 of 0.8875 and an MRR of 0.6425.
  It provides a strong keyword-based baseline.
- **Semantic:** Achieves a Recall@5 of 0.8750 and an MRR of 0.5796.
  Semantic retrieval alone performs below BM25 on these overall metrics.
- **Hybrid:** Achieves the highest Precision@5, Recall@5, and MRR.
  Combining keyword and semantic retrieval improves the overall ranking
  quality for this evaluation set.

Hybrid retrieval achieves an MRR improvement of 0.0804 over BM25 and
0.1433 over semantic retrieval.

## 3. Course-Level Results

The evaluation contains 20 questions for each course.

| Course | Method | Precision@5 | Recall@5 | MRR |
|---|---|---:|---:|---:|
| HIST102 | BM25 | 0.2100 | 0.9250 | 0.7125 |
| HIST102 | Semantic | 0.2000 | 0.8750 | 0.5833 |
| HIST102 | Hybrid | 0.2100 | 0.9250 | 0.7542 |
| SE101 | BM25 | 0.1900 | 0.8500 | 0.5725 |
| SE101 | Semantic | 0.1900 | 0.8750 | 0.5758 |
| SE101 | Hybrid | 0.2000 | 0.9250 | 0.6917 |

Hybrid retrieval achieves the highest MRR for both courses. It also
achieves the highest Recall@5 for SE101 and matches BM25's Recall@5
for HIST102.

## 4. RRF Ablation Results

The RRF ablation evaluates different reciprocal rank fusion constants:

| RRF k | Precision@5 | Recall@5 | MRR |
|---:|---:|---:|---:|
| 1 | 0.2050 | 0.9250 | 0.7092 |
| 5 | 0.2050 | 0.9250 | 0.7146 |
| 10 | 0.2050 | 0.9250 | 0.7229 |
| 30 | 0.2050 | 0.9250 | 0.7229 |
| 60 | 0.2050 | 0.9250 | 0.7229 |
| 100 | 0.2050 | 0.9250 | 0.7229 |
| 200 | 0.2050 | 0.9250 | 0.7229 |

### Interpretation of the Ablation

- At k=1, the overall MRR is 0.7092.
- At k=5, MRR increases to 0.7146.
- At k=10, MRR reaches 0.7229.
- Increasing k beyond 10 does not improve the reported overall
  Precision@5, Recall@5, or MRR.
- The results indicate that k=10 is sufficient to reach the best
  observed overall ranking metrics in this experiment.
- The existing project configuration uses k=60. It achieves the same
  reported overall retrieval metrics as k=10.

### Latency observations

| RRF k | P50 latency (ms) | P95 latency (ms) | Mean latency (ms) |
|---:|---:|---:|---:|
| 1 | 19.18 | 24.57 | 19.53 |
| 5 | 20.50 | 25.63 | 20.78 |
| 10 | 17.80 | 22.22 | 18.38 |
| 30 | 18.10 | 25.40 | 19.67 |
| 60 | 17.87 | 24.82 | 18.29 |
| 100 | 20.17 | 23.86 | 19.87 |
| 200 | 20.31 | 26.78 | 20.86 |

Latency does not decrease consistently as k increases. The measured
latencies vary across configurations. In this run, k=10 has the lowest
P50 and P95 latency, while k=60 has a slightly lower mean latency.

The small latency differences should not be treated as proof of a
general performance advantage without repeated measurements.

## 5. Conclusion

The measured results support hybrid retrieval as the strongest
retrieval approach among the three evaluated methods for this dataset.

Hybrid retrieval achieves:

- Precision@5: 0.2050
- Recall@5: 0.9250
- MRR: 0.7229

The RRF ablation shows that the best reported overall ranking metrics
are reached at k=10 and remain unchanged at larger tested values.

These conclusions are limited to the current 40-question evaluation
set and should not be generalized to all courses or datasets without
additional evaluation.

## 6. Reproducibility

All reported values are taken from the repository's committed CSV
evaluation summaries. The original CSV files remain the source of truth.
