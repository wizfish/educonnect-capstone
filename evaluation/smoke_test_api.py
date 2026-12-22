from __future__ import annotations

import argparse
import time
from pathlib import Path

import httpx


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_API_URL = 'http://127.0.0.1:8000'
DEFAULT_REPORT = SCRIPT_DIR / 'results' / 'smoke_test_report.txt'


class Checker:
    def __init__(self) -> None:
        self.rows: list[tuple[str, bool, str]] = []

    def check(self, name: str, condition: bool, detail: str) -> None:
        self.rows.append((name, bool(condition), detail))
        status = 'PASS' if condition else 'FAIL'
        print(f'[{status}] {name}: {detail}')

    def failed(self) -> list[tuple[str, bool, str]]:
        return [row for row in self.rows if not row[1]]


def main() -> None:
    parser = argparse.ArgumentParser(description='Run EduConnect API smoke tests')
    parser.add_argument('--api-url', default=DEFAULT_API_URL)
    parser.add_argument('--report', type=Path, default=DEFAULT_REPORT)
    parser.add_argument('--timeout', type=float, default=120.0)
    args = parser.parse_args()

    api_url = args.api_url.rstrip('/')
    checker = Checker()
    started = time.perf_counter()

    with httpx.Client(timeout=args.timeout) as client:
        health = client.get(f'{api_url}/api/health')
        health_data = health.json() if health.status_code == 200 else {}
        courses = health_data.get('courses', [])
        checker.check(
            'health endpoint',
            health.status_code == 200
            and health_data.get('status') == 'ok'
            and 'SE101' in courses
            and 'HIST102' in courses,
            f'status={health.status_code}, courses={courses}',
        )

        course_list = client.get(f'{api_url}/api/courses')
        course_rows = (
            course_list.json().get('courses', [])
            if course_list.status_code == 200
            else []
        )
        checker.check(
            'course list',
            course_list.status_code == 200 and len(course_rows) == 2,
            f'status={course_list.status_code}, count={len(course_rows)}',
        )

        se_docs = client.get(f'{api_url}/api/courses/SE101/documents')
        se_doc_rows = se_docs.json().get('documents', []) if se_docs.status_code == 200 else []
        checker.check(
            'SE101 documents',
            se_docs.status_code == 200
            and any(row.get('doc_id') == 'A01' for row in se_doc_rows),
            f'status={se_docs.status_code}, count={len(se_doc_rows)}',
        )

        hist_docs = client.get(f'{api_url}/api/courses/HIST102/documents')
        hist_doc_rows = (
            hist_docs.json().get('documents', [])
            if hist_docs.status_code == 200
            else []
        )
        checker.check(
            'HIST102 documents',
            hist_docs.status_code == 200
            and any(row.get('doc_id') == 'B01' for row in hist_doc_rows),
            f'status={hist_docs.status_code}, count={len(hist_doc_rows)}',
        )

        hybrid = client.post(
            f'{api_url}/api/search',
            json={
                'course_id': 'SE101',
                'query': 'What is black-box testing?',
                'mode': 'hybrid',
                'top_k': 5,
            },
        )
        hybrid_rows = hybrid.json().get('results', []) if hybrid.status_code == 200 else []
        hybrid_ids = [row.get('chunk_id') for row in hybrid_rows]
        checker.check(
            'SE101 hybrid search',
            hybrid.status_code == 200
            and len(hybrid_rows) == 5
            and all(row.get('course_id') == 'SE101' for row in hybrid_rows)
            and len(hybrid_ids) == len(set(hybrid_ids)),
            f'status={hybrid.status_code}, results={len(hybrid_rows)}, unique={len(set(hybrid_ids))}',
        )

        bm25 = client.post(
            f'{api_url}/api/search',
            json={
                'course_id': 'SE101',
                'query': 'black-box testing',
                'mode': 'bm25',
                'top_k': 5,
            },
        )
        checker.check(
            'SE101 BM25 search',
            bm25.status_code == 200,
            f'status={bm25.status_code}',
        )

        semantic = client.post(
            f'{api_url}/api/search',
            json={
                'course_id': 'HIST102',
                'query': 'Describe the Gadaa system',
                'mode': 'semantic',
                'top_k': 5,
            },
        )
        semantic_rows = (
            semantic.json().get('results', [])
            if semantic.status_code == 200
            else []
        )
        checker.check(
            'HIST102 semantic search isolation',
            semantic.status_code == 200
            and all(row.get('course_id') == 'HIST102' for row in semantic_rows),
            f'status={semantic.status_code}, results={len(semantic_rows)}',
        )

        bad_course = client.post(
            f'{api_url}/api/search',
            json={
                'course_id': 'BIO999',
                'query': 'test',
                'mode': 'hybrid',
                'top_k': 5,
            },
        )
        checker.check(
            'unknown course error',
            bad_course.status_code == 404,
            f'status={bad_course.status_code}',
        )

        bad_mode = client.post(
            f'{api_url}/api/search',
            json={
                'course_id': 'SE101',
                'query': 'test',
                'mode': 'invalid-mode',
                'top_k': 5,
            },
        )
        checker.check(
            'invalid mode error',
            bad_mode.status_code == 422,
            f'status={bad_mode.status_code}',
        )

        ask_se = client.post(
            f'{api_url}/api/ask',
            json={
                'course_id': 'SE101',
                'question': 'What is integration testing?',
                'top_k': 5,
            },
        )
        ask_se_data = ask_se.json() if ask_se.status_code == 200 else {}
        checker.check(
            'SE101 grounded answer',
            ask_se.status_code == 200
            and bool(ask_se_data.get('answer'))
            and isinstance(ask_se_data.get('citations'), list)
            and isinstance(ask_se_data.get('sources'), list),
            f'status={ask_se.status_code}, method={ask_se_data.get("generation_method")}',
        )

        ask_hist = client.post(
            f'{api_url}/api/ask',
            json={
                'course_id': 'HIST102',
                'question': 'When did the Oromo population movement occur?',
                'top_k': 5,
            },
        )
        ask_hist_data = ask_hist.json() if ask_hist.status_code == 200 else {}
        checker.check(
            'HIST102 grounded answer',
            ask_hist.status_code == 200
            and bool(ask_hist_data.get('answer'))
            and isinstance(ask_hist_data.get('citations'), list),
            f'status={ask_hist.status_code}, method={ask_hist_data.get("generation_method")}',
        )

    elapsed = time.perf_counter() - started
    failed = checker.failed()
    lines = [
        'EduConnect API Smoke Test',
        f'API URL: {api_url}',
        f'Checks: {len(checker.rows)}',
        f'Passed: {len(checker.rows) - len(failed)}',
        f'Failed: {len(failed)}',
        f'Elapsed seconds: {elapsed:.2f}',
        '',
    ]
    for name, passed, detail in checker.rows:
        status = 'PASS' if passed else 'FAIL'
        lines.append(f'[{status}] {name}: {detail}')

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('Report:', args.report)

    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
