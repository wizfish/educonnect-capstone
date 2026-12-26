from __future__ import annotations

import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
BACKEND_DIR = PROJECT_ROOT / 'backend'

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import connect  # noqa: E402
from app.retrieval.hybrid import HybridRetriever  # noqa: E402
from evaluate_retrieval import (  # noqa: E402
    DEFAULT_QUESTIONS,
    TOP_K,
    load_questions,
    mean,
    percentile,
    score_results,
    write_csv,
)


DEFAULT_OUT_DIR = SCRIPT_DIR / 'results'
DEFAULT_RRF_VALUES = '1,5,10,30,60,100,200'


def parse_rrf_values(text: str) -> list[int]:
    values: list[int] = []
    for part in text.split(','):
        part = part.strip()
        if not part:
            continue
        value = int(part)
        if value <= 0:
            raise ValueError('RRF k values must be positive integers')
        if value not in values:
            values.append(value)
    if not values:
        raise ValueError('At least one RRF k value is required')
    return values


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for row in rows:
        rrf_k = int(row['rrf_k'])
        groups[(rrf_k, row['course_id'])].append(row)
        groups[(rrf_k, 'ALL')].append(row)

    summary_rows: list[dict] = []
    for (rrf_k, course_id), group in sorted(groups.items()):
        latencies = [float(row['latency_ms']) for row in group]
        summary_rows.append(
            {
                'rrf_k': rrf_k,
                'course_id': course_id,
                'questions': len(group),
                'precision_at_5': round(
                    mean([float(row['precision_at_5']) for row in group]), 4
                ),
                'recall_at_5': round(
                    mean([float(row['recall_at_5']) for row in group]), 4
                ),
                'mrr': round(mean([float(row['mrr']) for row in group]), 4),
                'latency_p50_ms': round(percentile(latencies, 0.50), 2),
                'latency_p95_ms': round(percentile(latencies, 0.95), 2),
                'mean_latency_ms': round(mean(latencies), 2),
            }
        )
    return summary_rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Evaluate hybrid retrieval sensitivity to the RRF constant k.'
    )
    parser.add_argument('--questions', type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        '--rrf-values',
        default=DEFAULT_RRF_VALUES,
        help='Comma-separated positive RRF k values.',
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=0,
        help='Evaluate only the first N questions.',
    )
    args = parser.parse_args()

    rrf_values = parse_rrf_values(args.rrf_values)
    questions = load_questions(args.questions)
    if args.limit > 0:
        questions = questions[: args.limit]

    questions_by_course: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        questions_by_course[question['course_id']].append(question)

    rows: list[dict] = []
    conn = connect()
    try:
        for course_id, course_questions in sorted(questions_by_course.items()):
            retriever = HybridRetriever(conn=conn, course_id=course_id)
            for rrf_k in rrf_values:
                retriever.rrf_k = rrf_k
                retriever.search(
                    question='warm up query for latency measurement',
                    top_k=TOP_K,
                )

                for question in course_questions:
                    started = time.perf_counter()
                    results, _ = retriever.search(
                        question=question['question'],
                        top_k=TOP_K,
                    )
                    latency_ms = (time.perf_counter() - started) * 1000.0
                    metrics = score_results(
                        results=results,
                        gold_doc_id=question['doc_id'],
                        gold_pages=question['gold_page_list'],
                    )
                    rows.append(
                        {
                            'rrf_k': rrf_k,
                            'question_id': question['question_id'],
                            'course_id': course_id,
                            'category': question['category'],
                            'question': question['question'],
                            'gold_pages': question['gold_pages'],
                            'latency_ms': round(latency_ms, 3),
                            **metrics,
                            'top_5_chunk_ids': ';'.join(
                                result['chunk_id'] for result in results[:TOP_K]
                            ),
                        }
                    )
    finally:
        conn.close()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    result_fields = [
        'rrf_k',
        'question_id',
        'course_id',
        'category',
        'question',
        'gold_pages',
        'precision_at_5',
        'recall_at_5',
        'mrr',
        'first_relevant_rank',
        'relevant_in_top_5',
        'latency_ms',
        'retrieved_pages',
        'gold_page_keys',
        'top_5_chunk_ids',
    ]
    write_csv(args.out_dir / 'rrf_ablation_results.csv', rows, result_fields)

    summary_rows = summarize(rows)
    summary_fields = [
        'rrf_k',
        'course_id',
        'questions',
        'precision_at_5',
        'recall_at_5',
        'mrr',
        'latency_p50_ms',
        'latency_p95_ms',
        'mean_latency_ms',
    ]
    write_csv(
        args.out_dir / 'rrf_ablation_summary.csv',
        summary_rows,
        summary_fields,
    )

    print('RRF sensitivity evaluation complete')
    print(f'Questions: {len(questions)} | RRF k values: {rrf_values}')
    print(args.out_dir / 'rrf_ablation_summary.csv')
    print('Overall results:')
    for row in summary_rows:
        if row['course_id'] == 'ALL':
            print(
                '  k={} | P@5={:.4f} | R@5={:.4f} | MRR={:.4f} | p95={:.2f} ms'.format(
                    row['rrf_k'],
                    row['precision_at_5'],
                    row['recall_at_5'],
                    row['mrr'],
                    row['latency_p95_ms'],
                )
            )


if __name__ == '__main__':
    main()
