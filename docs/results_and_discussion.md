# EduConnect Results and Discussion

These results come from the committed evaluation files. The question set contains 40 student-authored questions (20 SE101 and 20 HIST102) and is marked as pending lecturer review.

## Retrieval results

All values are page-level averages over 40 questions.

| Mode | Precision@5 | Recall@5 | MRR | Latency p50 (ms) | Latency p95 (ms) |
|---|---:|---:|---:|---:|---:|
| BM25 | 0.200 | 0.888 | 0.643 | 1.08 | 2.48 |
| Semantic | 0.195 | 0.875 | 0.580 | 11.30 | 12.97 |
| Hybrid RRF | 0.205 | 0.925 | 0.723 | 12.50 | 15.47 |

Per-course results:

| Course | Mode | Precision@5 | Recall@5 | MRR | Latency p50 (ms) | Latency p95 (ms) |
|---|---|---:|---:|---:|---:|---:|
| SE101 | BM25 | 0.190 | 0.850 | 0.573 | 1.86 | 2.53 |
| SE101 | Semantic | 0.190 | 0.875 | 0.576 | 11.29 | 13.04 |
| SE101 | Hybrid RRF | 0.200 | 0.925 | 0.692 | 13.29 | 15.64 |
| HIST102 | BM25 | 0.210 | 0.925 | 0.713 | 0.55 | 0.91 |
| HIST102 | Semantic | 0.200 | 0.875 | 0.583 | 11.51 | 12.85 |
| HIST102 | Hybrid RRF | 0.210 | 0.925 | 0.754 | 11.70 | 13.59 |

## RAG results

| Scope | Refusal rate | Citation valid rate | Gold-page hit rate | Mean citations | Correctness mean (0-2) | Correct or partial | Fully correct | Citation accuracy | Latency p50 (ms) | Latency p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 0.000 | 0.950 | 0.825 | 2.95 | 1.225 | 0.825 | 0.400 | 0.750 | 567.23 | 1571.06 |
| SE101 | 0.000 | 0.900 | 0.800 | 2.90 | 1.200 | 0.850 | 0.350 | 0.750 | 595.49 | 1911.76 |
| HIST102 | 0.000 | 1.000 | 0.850 | 3.00 | 1.250 | 0.800 | 0.450 | 0.750 | 551.75 | 591.35 |

## Interpretation

### Retrieval

- Hybrid RRF achieved the best overall Recall@5 (0.925) and MRR (0.723).
- Compared with BM25, hybrid improved Recall@5 by 3.75 percentage points and MRR by 8.04 percentage points.
- Semantic-only retrieval underperformed BM25 on MRR in this small two-course collection.
- Hybrid retrieval increased p50 latency from 1.08 ms for BM25 to 12.50 ms, which is still well below one hundred milliseconds.
- Precision@5 is low in absolute terms because most questions have only one annotated gold page. A perfect top-5 containing that one relevant page can therefore score at most 0.200 under the page-level Precision@5 formula.
- The largest hybrid gain occurred on SE101, where Recall@5 increased from 0.850 to 0.925 and MRR increased from 0.573 to 0.692.

### Grounded answering and citations

- All 40 saved responses were non-refusals.
- Automatic citation validation passed for 38 of 40 responses (0.950). The two failed responses were the two LLM-generated rows in the saved run.
- The gold evidence page was cited in 82.5 percent of answers.
- Manual answer correctness averaged 1.225 on a 0 to 2 scale; 82.5 percent of answers were at least partially correct and 40 percent were fully correct.
- Manual citation accuracy was 0.750 under the stricter gold-evidence rubric: a response received 1 only when its citations included the required evidence page and supported a correct or partial answer.
- Median end-to-end answering latency was 567.23 ms and p95 was 1571.06 ms.

## Important limitation

The saved RAG run contains 38 extractive-fallback responses and only 2 LLM responses. The provider returned HTTP 429 rate-limit errors during the run. Therefore, the latency and quality results mostly describe the fallback path rather than unrestricted LLM generation. If time permits, rerun the evaluation with slower request spacing, then rescore the two manual columns and regenerate this summary. Do not hide this limitation in the report.

## Suggested discussion paragraph

The evaluation shows that hybrid RRF improves page-level retrieval quality over BM25 on the combined 40-question set, especially in Recall@5 and MRR. The latency cost is small in absolute terms, although it is noticeably higher than keyword-only BM25 because semantic encoding is required. Hybrid fusion also outperformed semantic-only retrieval on MRR, indicating that keyword evidence remains valuable for terminology-heavy course questions. For grounded answering, the system produced answers for every question and cited the annotated gold page in most cases, but the saved run was dominated by extractive fallback because the external LLM provider imposed rate limits. Consequently, the current RAG scores should be interpreted mainly as evidence of grounded fallback behavior rather than full LLM generation quality.
