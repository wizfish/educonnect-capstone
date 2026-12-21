from __future__ import annotations

import argparse
import csv
import re
import statistics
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


DEFAULT_QUESTIONS = SCRIPT_DIR / 'questions.csv'
DEFAULT_OUT_DIR = SCRIPT_DIR / 'results'
TOP_K = 5


def parse_pages(value: str) -> list[int]:
    return sorted(
        {
            int(part)
            for part in re.split(r'[;|, ]+', (value or '').strip())
            if part.isdigit()
        }
    )


def load_questions(path: Path) -> list[dict]:
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))

    for row in rows:
        row['course_id'] = row['course_id'].strip().upper()
        row['doc_id'] = row['doc_id'].strip().upper()
        row['gold_page_list'] = parse_pages(row['gold_pages'])
        if not row['gold_page_list']:
            raise ValueError(
                f'Question {row['question_id']} has no valid gold pages'
            )
    return rows


def result_pages(result: dict) -> list[int]:
    start = result.get('page_start')
    end = result.get('page_end')
    if start is None:
        return []
    if end is None or end < start:
        end = start
    return list(range(int(start), int(end) + 1))


def page_key(result: dict, page: int) -> tuple[str, int]:
    return (str(result.get('doc_id', '')).upper(), int(page))


def score_results(
    results: list[dict],
    gold_doc_id: str,
    gold_pages: list[int],
) -> dict:
    gold_keys = {(gold_doc_id.upper(), page) for page in gold_pages}

    ranked_pages: list[tuple[str, int]] = []
    seen_pages: set[tuple[str, int]] = set()

    for result in results:
        for page in result_pages(result):
            key = page_key(result, page)
            if key not in seen_pages:
                seen_pages.add(key)
                ranked_pages.append(key)

    top_results = results[:TOP_K]
    retrieved_page_set = {
        page_key(result, page)
        for result in top_results
        for page in result_pages(result)
    }

    relevant_in_top_5 = len(retrieved_page_set.intersection(gold_keys))
    precision_at_5 = relevant_in_top_5 / TOP_K
    recall_at_5 = relevant_in_top_5 / len(gold_keys)

    reciprocal_rank = 0.0
    for rank, key in enumerate(ranked_pages[:TOP_K], start=1):
        if key in gold_keys:
            reciprocal_rank = 1.0 / rank
            break

    first_relevant_rank = (
        int(round(1.0 / reciprocal_rank)) if reciprocal_rank > 0 else ''
    )

    return {
        'precision_at_5': precision_at_5,
        'recall_at_5': recall_at_5,
        'mrr': reciprocal_rank,
        'first_relevant_rank': first_relevant_rank,
        'relevant_in_top_5': relevant_in_top_5,
        'retrieved_pages': ';'.join(
            f'{doc_id}:{page}' for doc_id, page in ranked_pages[:TOP_K]
        ),
        'gold_page_keys': ';'.join(
            f'{doc_id}:{page}' for doc_id, page in sorted(gold_keys)
        ),
    }


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row['mode'], row['course_id'])].append(row)
        groups[(row['mode'], 'ALL')].append(row)

    summary_rows = []
    for (mode, course_id), group in sorted(groups.items()):
        latencies = [float(row['latency_ms']) for row in group]
        summary_rows.append(
            {
                'mode': mode,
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


def run_mode(
    retriever: HybridRetriever,
    mode: str,
    question: str,
) -> tuple[list[dict], float]:
    started = time.perf_counter()
    if mode == 'bm25':
        results = retriever.bm25.search(question, top_k=TOP_K)
    elif mode == 'semantic':
        results, _ = retriever.semantic.search(
            question=question,
            course_id=retriever.course_id,
            top_k=TOP_K,
        )
    elif mode == 'hybrid':
        results, _ = retriever.search(question=question, top_k=TOP_K)
    else:
        raise ValueError(f'Unknown retrieval mode: {mode}')
    latency_ms = (time.perf_counter() - started) * 1000.0
    return results, latency_ms


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Evaluate BM25, semantic, and hybrid retrieval'
    )
    parser.add_argument('--questions', type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        '--modes',
        default='bm25,semantic,hybrid',
        help='Comma-separated modes: bm25,semantic,hybrid',
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=0,
        help='Evaluate only the first N questions',
    )
    args = parser.parse_args()

    questions = load_questions(args.questions)
    if args.limit > 0:
        questions = questions[: args.limit]

    modes = [mode.strip().lower() for mode in args.modes.split(',') if mode.strip()]
    rows: list[dict] = []
    questions_by_course: dict[str, list[dict]] = defaultdict(list)
    for question in questions:
        questions_by_course[question['course_id']].append(question)

    conn = connect()
    try:
        for course_id, course_questions in sorted(questions_by_course.items()):
            retriever = HybridRetriever(conn=conn, course_id=course_id)

            for mode in modes:
                run_mode(retriever, mode, 'warm up query for latency measurement')

            for question in course_questions:
                for mode in modes:
                    results, latency_ms = run_mode(
                        retriever, mode, question['question']
                    )
                    metrics = score_results(
                        results=results,
                        gold_doc_id=question['doc_id'],
                        gold_pages=question['gold_page_list'],
                    )
                    rows.append(
                        {
                            'question_id': question['question_id'],
                            'course_id': course_id,
                            'category': question['category'],
                            'mode': mode,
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
        'question_id',
        'course_id',
        'category',
        'mode',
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
    write_csv(args.out_dir / 'retrieval_results.csv', rows, result_fields)

    summary_rows = summarize(rows)
    summary_fields = [
        'mode',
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
        args.out_dir / 'retrieval_summary.csv',
        summary_rows,
        summary_fields,
    )

    mode_text = ', '.join(modes)
    print('Retrieval evaluation complete')
    print(f'Questions: {len(questions)} | Modes: {mode_text}')
    print(args.out_dir / 'retrieval_summary.csv')


if __name__ == '__main__':
    main()
