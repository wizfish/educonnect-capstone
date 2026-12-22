from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_RESULTS_DIR = SCRIPT_DIR / 'results'
DEFAULT_OUT_DIR = SCRIPT_DIR / 'figures'


def read_csv(path: Path) -> list[dict]:
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def add_value_labels(ax, bars, fmt: str = '{:.3f}') -> None:
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            fmt.format(height),
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 3),
            textcoords='offset points',
            ha='center',
            va='bottom',
            fontsize=8,
        )


def make_retrieval_metrics(rows: list[dict], out_dir: Path) -> None:
    all_rows = {row['mode']: row for row in rows if row['course_id'] == 'ALL'}
    modes = ['bm25', 'semantic', 'hybrid']
    labels = ['BM25', 'Semantic', 'Hybrid RRF']
    metrics = [
        ('precision_at_5', 'Precision@5'),
        ('recall_at_5', 'Recall@5'),
        ('mrr', 'MRR'),
    ]

    x = np.arange(len(metrics))
    width = 0.24
    fig, ax = plt.subplots(figsize=(9, 5))

    for index, mode in enumerate(modes):
        values = [float(all_rows[mode][key]) for key, _ in metrics]
        bars = ax.bar(
            x + (index - 1) * width,
            values,
            width,
            label=labels[index],
        )
        add_value_labels(ax, bars)

    ax.set_title('Page-Level Retrieval Performance (40 Questions)')
    ax.set_ylabel('Score')
    ax.set_xticks(x)
    ax.set_xticklabels([label for _, label in metrics])
    ax.set_ylim(0, 1.05)
    ax.grid(axis='y', alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / 'retrieval_metrics.png', dpi=180)
    plt.close(fig)


def make_retrieval_latency(rows: list[dict], out_dir: Path) -> None:
    all_rows = {row['mode']: row for row in rows if row['course_id'] == 'ALL'}
    modes = ['bm25', 'semantic', 'hybrid']
    labels = ['BM25', 'Semantic', 'Hybrid RRF']
    p50 = [float(all_rows[mode]['latency_p50_ms']) for mode in modes]
    p95 = [float(all_rows[mode]['latency_p95_ms']) for mode in modes]

    x = np.arange(len(modes))
    width = 0.34
    fig, ax = plt.subplots(figsize=(8, 5))
    bars50 = ax.bar(x - width / 2, p50, width, label='p50 latency')
    bars95 = ax.bar(x + width / 2, p95, width, label='p95 latency')
    add_value_labels(ax, bars50, '{:.2f}')
    add_value_labels(ax, bars95, '{:.2f}')

    ax.set_title('Retrieval Latency by Method')
    ax.set_ylabel('Latency (ms)')
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.grid(axis='y', alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / 'retrieval_latency.png', dpi=180)
    plt.close(fig)


def make_rag_quality(rows: list[dict], out_dir: Path) -> None:
    overall = next(row for row in rows if row['scope'] == 'all')
    metrics = [
        ('manual_correctness_ge1_rate', 'Correct or partial'),
        ('manual_correctness_full_rate', 'Fully correct'),
        ('citations_valid_rate', 'Citation valid'),
        ('citation_gold_page_hit_rate', 'Gold page hit'),
        ('manual_citation_accuracy_mean', 'Citation accuracy'),
    ]
    labels = [label for _, label in metrics]
    values = [float(overall[key]) for key, _ in metrics]

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(labels, values)
    add_value_labels(ax, bars)
    ax.set_title('Grounded QA Quality Indicators (40 Questions)')
    ax.set_ylabel('Rate or Mean Score')
    ax.set_ylim(0, 1.08)
    ax.tick_params(axis='x', rotation=15)
    ax.grid(axis='y', alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_dir / 'rag_quality.png', dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description='Generate EduConnect result charts')
    parser.add_argument('--results-dir', type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    retrieval_rows = read_csv(args.results_dir / 'retrieval_summary.csv')
    rag_rows = read_csv(args.results_dir / 'rag_summary.csv')

    make_retrieval_metrics(retrieval_rows, args.out_dir)
    make_retrieval_latency(retrieval_rows, args.out_dir)
    make_rag_quality(rag_rows, args.out_dir)

    print('Charts written to', args.out_dir)
    for name in (
        'retrieval_metrics.png',
        'retrieval_latency.png',
        'rag_quality.png',
    ):
        print(' -', args.out_dir / name)


if __name__ == '__main__':
    main()
