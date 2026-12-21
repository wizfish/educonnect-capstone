from __future__ import annotations

import argparse
import csv
import re
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_QUESTIONS = SCRIPT_DIR / 'questions.csv'
DEFAULT_OUT_DIR = SCRIPT_DIR / 'results'
DEFAULT_API_URL = 'http://127.0.0.1:8000'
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
            raise ValueError(f'Question {row['question_id']} has no gold pages')
    return rows


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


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


def to_float(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def as_bool(value) -> bool:
    return str(value).strip().lower() in {'true', '1', 'yes'}


def format_counter(counter: Counter) -> str:
    return ';'.join(
        f'{key}:{count}' for key, count in sorted(counter.items())
    )


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        groups[('all', 'ALL')].append(row)
        groups[('course', row['course_id'])].append(row)

    summary = []
    for (scope, course_id), group in sorted(groups.items()):
        if not group:
            continue

        latencies = [
            float(row['total_latency_ms'])
            for row in group
            if to_float(row.get('total_latency_ms', '')) is not None
        ]
        refusals = [as_bool(row.get('insufficient_evidence', '')) for row in group]
        citations_valid = [as_bool(row.get('citations_valid', '')) for row in group]
        citation_hits = [
            as_bool(row.get('citation_gold_page_hit', '')) for row in group
        ]
        correctness_scores = [
            score
            for score in (
                to_float(row.get('answer_correctness_manual', ''))
                for row in group
            )
            if score is not None
        ]
        citation_accuracy_scores = [
            score
            for score in (
                to_float(row.get('citation_accuracy_manual', ''))
                for row in group
            )
            if score is not None
        ]

        summary.append(
            {
                'scope': scope,
                'course_id': course_id,
                'questions': len(group),
                'refusal_rate': round(mean([float(v) for v in refusals]), 4),
                'citations_valid_rate': round(
                    mean([float(v) for v in citations_valid]), 4
                ),
                'citation_gold_page_hit_rate': round(
                    mean([float(v) for v in citation_hits]), 4
                ),
                'mean_citation_count': round(
                    mean(
                        [
                            float(row.get('citation_count', 0) or 0)
                            for row in group
                        ]
                    ),
                    3,
                ),
                'latency_p50_ms': round(percentile(latencies, 0.50), 2),
                'latency_p95_ms': round(percentile(latencies, 0.95), 2),
                'manual_correctness_n': len(correctness_scores),
                'manual_correctness_mean': (
                    round(mean(correctness_scores), 4)
                    if correctness_scores
                    else ''
                ),
                'manual_correctness_ge1_rate': (
                    round(
                        mean(
                            [
                                1.0 if score >= 1 else 0.0
                                for score in correctness_scores
                            ]
                        ),
                        4,
                    )
                    if correctness_scores
                    else ''
                ),
                'manual_correctness_full_rate': (
                    round(
                        mean(
                            [
                                1.0 if score >= 2 else 0.0
                                for score in correctness_scores
                            ]
                        ),
                        4,
                    )
                    if correctness_scores
                    else ''
                ),
                'manual_citation_accuracy_n': len(citation_accuracy_scores),
                'manual_citation_accuracy_mean': (
                    round(mean(citation_accuracy_scores), 4)
                    if citation_accuracy_scores
                    else ''
                ),
                'generation_methods': format_counter(
                    Counter(
                        str(row.get('generation_method', '')) for row in group
                    )
                ),
                'llm_models': format_counter(
                    Counter(str(row.get('llm_model', '')) for row in group)
                ),
            }
        )
    return summary


def citation_fields(
    response: dict,
    gold_doc_id: str,
    gold_pages: list[int],
) -> tuple[str, str]:
    gold_keys = {(gold_doc_id.upper(), page) for page in gold_pages}
    citation_pairs = []
    cited_keys = set()
    for citation in response.get('citations') or []:
        doc_id = str(citation.get('doc_id', '')).upper()
        page = citation.get('page')
        if page is None:
            continue
        page_number = int(page)
        citation_pairs.append(f'{doc_id}:{page_number}')
        cited_keys.add((doc_id, page_number))
    return (
        ';'.join(citation_pairs),
        'true' if cited_keys.intersection(gold_keys) else 'false',
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Call the EduConnect /api/ask endpoint for every question'
    )
    parser.add_argument('--questions', type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--api-url', default=DEFAULT_API_URL)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument(
        '--resume',
        action='store_true',
        help='Skip question_ids already present in rag_results.csv',
    )
    parser.add_argument('--timeout', type=float, default=180.0)
    parser.add_argument(
        '--sleep-seconds',
        type=float,
        default=0.0,
        help='Delay between API calls to avoid provider rate limits',
    )
    parser.add_argument(
        '--retry-fallbacks',
        action='store_true',
        help='With --resume, retry fallback rows and invalid-citation rows',
    )
    args = parser.parse_args()

    questions = load_questions(args.questions)
    if args.limit > 0:
        questions = questions[: args.limit]

    results_path = args.out_dir / 'rag_results.csv'
    summary_path = args.out_dir / 'rag_summary.csv'
    fields = [
        'question_id',
        'course_id',
        'category',
        'question',
        'gold_answer',
        'gold_pages',
        'answer',
        'answer_correctness_manual',
        'citation_accuracy_manual',
        'insufficient_evidence',
        'citations_valid',
        'validation_issue_count',
        'generation_method',
        'llm_model',
        'citation_count',
        'cited_pages',
        'citation_gold_page_hit',
        'total_latency_ms',
        'citation_validation_issues',
        'notes',
    ]

    existing: list[dict] = []
    if args.resume and results_path.exists():
        with results_path.open(
            'r', encoding='utf-8-sig', newline=''
        ) as handle:
            existing = list(csv.DictReader(handle))

    rows_by_id = {row['question_id']: row for row in existing}
    completed_ids = set(rows_by_id) if args.resume else set()

    api_url = args.api_url.rstrip('/')
    with httpx.Client(timeout=args.timeout) as client:
        health = client.get(f'{api_url}/api/health')
        health.raise_for_status()
        print('API health:', health.json())

        for index, question in enumerate(questions, start=1):
            question_id = question['question_id']
            if question_id in completed_ids:
                previous = rows_by_id[question_id]
                previous_method = str(previous.get('generation_method', '')).lower()
                previous_valid = str(
                    previous.get('citations_valid', '')
                ).strip().lower() in {'true', '1', 'yes'}
                if not args.retry_fallbacks or (
                    previous_method.startswith('llm') and previous_valid
                ):
                    print(f'[{index}/{len(questions)}] skip {question_id} (resume)')
                    continue

            payload = {
                'course_id': question['course_id'],
                'question': question['question'],
                'top_k': TOP_K,
            }
            response = client.post(f'{api_url}/api/ask', json=payload)
            response.raise_for_status()
            data = response.json()

            cited_pages, gold_hit = citation_fields(
                data,
                question['doc_id'],
                question['gold_page_list'],
            )
            issues = data.get('citation_validation_issues') or []
            previous = rows_by_id.get(question_id, {})
            row = {
                'question_id': question_id,
                'course_id': question['course_id'],
                'category': question['category'],
                'question': question['question'],
                'gold_answer': question['gold_answer'],
                'gold_pages': question['gold_pages'],
                'answer': data.get('answer', ''),
                'answer_correctness_manual': previous.get(
                    'answer_correctness_manual', ''
                ),
                'citation_accuracy_manual': previous.get(
                    'citation_accuracy_manual', ''
                ),
                'insufficient_evidence': data.get('insufficient_evidence', ''),
                'citations_valid': data.get('citations_valid', ''),
                'validation_issue_count': len(issues),
                'generation_method': data.get('generation_method', ''),
                'llm_model': data.get('llm_model', ''),
                'citation_count': len(data.get('citations') or []),
                'cited_pages': cited_pages,
                'citation_gold_page_hit': gold_hit,
                'total_latency_ms': round(
                    float(data.get('total_latency_ms', 0.0)), 3
                ),
                'citation_validation_issues': ';'.join(
                    str(item) for item in issues
                ),
                'notes': previous.get('notes', ''),
            }
            rows_by_id[question_id] = row
            current_rows = [
                rows_by_id[item['question_id']]
                for item in questions
                if item['question_id'] in rows_by_id
            ]
            write_csv(results_path, current_rows, fields)
            print(
                f'[{index}/{len(questions)}] {question_id} | '
                f'method={row['generation_method']} | '
                f'latency={row['total_latency_ms']:.0f} ms'
            )
            if args.sleep_seconds > 0:
                time.sleep(args.sleep_seconds)

    final_rows = [
        rows_by_id[item['question_id']]
        for item in questions
        if item['question_id'] in rows_by_id
    ]
    write_csv(results_path, final_rows, fields)

    summary_rows = summarize(final_rows)
    summary_fields = [
        'scope',
        'course_id',
        'questions',
        'refusal_rate',
        'citations_valid_rate',
        'citation_gold_page_hit_rate',
        'mean_citation_count',
        'latency_p50_ms',
        'latency_p95_ms',
        'manual_correctness_n',
        'manual_correctness_mean',
        'manual_correctness_ge1_rate',
        'manual_correctness_full_rate',
        'manual_citation_accuracy_n',
        'manual_citation_accuracy_mean',
        'generation_methods',
        'llm_models',
    ]
    write_csv(summary_path, summary_rows, summary_fields)

    print('RAG evaluation complete')
    print(results_path)
    print(summary_path)


if __name__ == '__main__':
    main()
