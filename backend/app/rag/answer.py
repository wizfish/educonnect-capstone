import argparse
import json
import os
import re
import unicodedata
from collections import defaultdict

from dotenv import load_dotenv

from app.db import PROJECT_ROOT, connect
from app.retrieval.bm25 import search_bm25, tokenize
from app.retrieval.hybrid import search_hybrid
from app.retrieval.semantic import search_semantic

MIN_SEMANTIC_SCORE = 0.30
MAX_SOURCE_CHARS = 2200
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
INLINE_CITATION_RE = re.compile(
    r"\[([A-Za-z0-9_-]+)(?:\s*,?\s*p\.\s*(\d+))?\]",
    re.IGNORECASE,
)

REPLACEMENTS = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00ad": "",
    }
)


def normalize_for_match(text: str) -> str:
    value = unicodedata.normalize("NFKC", text or "").translate(REPLACEMENTS)
    value = re.sub(r"-\s+", "-", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip().lower()


def parse_page(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    match = re.search(r"\d+", str(value or ""))
    return int(match.group()) if match else None


def parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def split_sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return []
    return [
        sentence.strip()
        for sentence in SENTENCE_SPLIT_RE.split(cleaned)
        if sentence.strip()
    ]


def validate_citations(
    answer: str,
    citations,
    retrieved_results: list[dict],
) -> tuple[str, list[dict], list[str]]:
    issues = []
    by_chunk = {
        result["chunk_id"]: result for result in retrieved_results
    }
    by_chunk_lower = {
        chunk_id.lower(): chunk for chunk_id, chunk in by_chunk.items()
    }

    retrieved_pages = set()
    canonical_doc_ids = {}
    for result in retrieved_results:
        doc_id = result["doc_id"]
        canonical_doc_ids[doc_id.upper()] = doc_id
        page_start = result.get("page_start")
        page_end = result.get("page_end")
        if page_start is None:
            continue
        if page_end is None or page_end < page_start:
            page_end = page_start
        for page in range(page_start, page_end + 1):
            retrieved_pages.add((doc_id.upper(), page))

    if not isinstance(citations, list):
        issues.append("citations_field_is_not_a_list")
        citations = []

    valid_citations = []
    seen = set()

    for raw in citations:
        if not isinstance(raw, dict):
            issues.append("citation_is_not_an_object")
            continue

        chunk_id = str(raw.get("chunk_id", "")).strip()
        chunk = by_chunk.get(chunk_id)
        if chunk is None:
            issues.append(
                f"chunk_not_in_retrieved_sources:{chunk_id or 'missing'}"
            )
            continue

        doc_id = str(raw.get("doc_id", "")).strip()
        if doc_id.upper() != chunk["doc_id"].upper():
            issues.append(f"doc_id_mismatch:{chunk_id}")
            continue

        page = parse_page(raw.get("page"))
        page_start = chunk.get("page_start")
        page_end = chunk.get("page_end")

        if page_start is None:
            if page is not None:
                issues.append(f"page_should_be_null:{chunk_id}")
                continue
        else:
            if page is None:
                issues.append(f"page_missing:{chunk_id}")
                continue
            if page_end is None:
                page_end = page_start
            if page < page_start or page > page_end:
                issues.append(f"page_mismatch:{chunk_id}")
                continue

        quote = normalize_for_match(str(raw.get("quote", "")))
        if len(quote) < 10:
            issues.append(f"quote_too_short:{chunk_id}")
            continue
        if quote not in normalize_for_match(chunk["text"]):
            issues.append(f"quote_not_in_source:{chunk_id}")
            continue

        key = (chunk_id, quote)
        if key in seen:
            continue
        seen.add(key)

        valid_citations.append(
            {
                "chunk_id": chunk_id,
                "doc_id": chunk["doc_id"],
                "page": page,
                "quote": str(raw.get("quote", "")).strip(),
            }
        )

    valid_pairs = {
        (citation["doc_id"].upper(), citation["page"])
        for citation in valid_citations
        if citation["page"] is not None
    }
    valid_chunks = {
        citation["chunk_id"] for citation in valid_citations
    }

    def replace_marker(match):
        marker_value = match.group(1)
        raw_page = match.group(2)

        if raw_page is not None:
            doc_id = marker_value
            page = int(raw_page)
            key = (doc_id.upper(), page)

            if key not in retrieved_pages:
                issues.append(
                    f"inline_citation_not_retrieved:{doc_id}_p{page}"
                )
                return ""
            if key not in valid_pairs:
                issues.append(
                    f"inline_citation_without_valid_quote:{doc_id}_p{page}"
                )
                return ""

            canonical_doc_id = canonical_doc_ids[doc_id.upper()]
            return f"[{canonical_doc_id} p. {page}]"

        chunk = by_chunk.get(marker_value) or by_chunk_lower.get(
            marker_value.lower()
        )
        if chunk is None:
            issues.append(f"inline_chunk_not_retrieved:{marker_value}")
            return ""
        canonical_chunk_id = chunk["chunk_id"]
        if canonical_chunk_id not in valid_chunks:
            issues.append(
                f"inline_citation_without_valid_quote:{canonical_chunk_id}"
            )
            return ""

        canonical_doc_id = chunk["doc_id"]
        page = chunk.get("page_start")
        if page is None:
            return f"[{canonical_doc_id}]"
        return f"[{canonical_doc_id} p. {page}]"

    cleaned_answer = INLINE_CITATION_RE.sub(replace_marker, answer or "")
    cleaned_answer = re.sub(r"[ \t]{2,}", " ", cleaned_answer)
    cleaned_answer = re.sub(r"\s+([.,;:!?])", r"\1", cleaned_answer)
    cleaned_answer = cleaned_answer.strip()

    return cleaned_answer, valid_citations, issues


def evidence_is_sufficient(
    results: list[dict],
    retrieval_mode: str,
) -> tuple[bool, str | None]:
    if not results:
        return False, "no_results"

    if retrieval_mode == "hybrid":
        has_bm25 = any(
            result.get("bm25_rank") is not None for result in results
        )
        semantic_scores = [
            result.get("semantic_score") or 0.0 for result in results
        ]
        if not has_bm25 and max(semantic_scores) < MIN_SEMANTIC_SCORE:
            return False, "weak_semantic_and_no_bm25_match"

    elif retrieval_mode == "semantic":
        semantic_scores = [
            result.get("score") or 0.0 for result in results
        ]
        if max(semantic_scores) < MIN_SEMANTIC_SCORE:
            return False, "weak_semantic_match"

    return True, None


def build_messages(
    question: str,
    course_id: str,
    results: list[dict],
) -> list[dict]:
    source_blocks = []
    for index, result in enumerate(results, start=1):
        text = result.get("text", "")
        if len(text) > MAX_SOURCE_CHARS:
            text = text[:MAX_SOURCE_CHARS].rsplit(" ", 1)[0] + " ..."
        source_blocks.append(
            f"[SOURCE {index}]\n"
            f"chunk_id: {result['chunk_id']}\n"
            f"doc_id: {result['doc_id']}\n"
            f"title: {result['title']}\n"
            f"page: {result.get('page_start')}\n"
            f"text: {text}"
        )

    system_prompt = (
        "You are EduConnect, an academic question-answering assistant. "
        "Answer ONLY from the provided SOURCE passages for the selected course. "
        "Do not use outside knowledge. If the sources do not contain enough "
        "evidence, set insufficient_evidence to true and give a brief refusal.\n\n"
        "Return valid JSON only with this exact structure:\n"
        "{\n"
        '  "answer": "concise answer with inline citations like [A01 p. 421]",\n'
        '  "citations": [\n'
        '    {"chunk_id": "A01_p421_c01", "doc_id": "A01", '
        '"page": 421, "quote": "exact excerpt from that source"}\n'
        "  ],\n"
        '  "insufficient_evidence": false\n'
        "}\n\n"
        "Rules:\n"
        "- Every factual claim must have an inline citation like [A01 p. 421] "
        "using doc_id and page.\n"
        "- Use only chunk_id, doc_id, and page values from the SOURCE list.\n"
        "- Never use a chunk_id such as [A01_p421_c01] as an inline citation.\n"
        "- Each quote must be an exact excerpt copied from that source and "
        "must be no longer than 30 words.\n"
        "- Do not invent citations, page numbers, or quotes.\n"
        "- If the sources are insufficient, set insufficient_evidence to true, "
        "give a brief refusal, and return an empty citations list."
    )

    user_prompt = (
        f"COURSE: {course_id}\n"
        f"QUESTION: {question}\n\n"
        "SOURCES:\n\n"
        + "\n\n".join(source_blocks)
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def parse_json_object(text: str) -> dict:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("LLM response did not contain a JSON object")
        parsed = json.loads(cleaned[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("LLM response JSON must be an object")
    return parsed


def get_llm_settings() -> dict | None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)

    base_url = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()

    if (
        not base_url
        or "your-provider.example" in base_url
        or not api_key
        or api_key == "replace_me"
        or not model
        or model == "replace_me"
    ):
        return None

    return {
        "base_url": base_url,
        "api_key": api_key,
        "model": model,
    }


def call_llm(
    question: str,
    course_id: str,
    results: list[dict],
) -> tuple[dict, str]:
    import httpx

    settings = get_llm_settings()
    if settings is None:
        raise RuntimeError("LLM is not configured")

    url = f"{settings['base_url']}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings['api_key']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings["model"],
        "messages": build_messages(question, course_id, results),
        "temperature": 0.0,
        "max_tokens": 800,
    }

    with httpx.Client(timeout=httpx.Timeout(90.0, connect=15.0)) as client:
        response = client.post(
            url,
            headers=headers,
            json={**payload, "response_format": {"type": "json_object"}},
        )
        if response.status_code in {400, 422}:
            response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    content = data["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("LLM response content is not text")

    return parse_json_object(content), settings["model"]


def make_inline_marker(result: dict) -> str:
    page = result.get("page_start")
    if page is None:
        page = result.get("page")
    if page is None:
        return f"[{result['doc_id']}]"
    return f"[{result['doc_id']} p. {page}]"


def select_extractive_sentences(
    question: str,
    results: list[dict],
) -> list[tuple[str, dict]]:
    query_tokens = set(tokenize(question))
    candidates = []

    for result_position, result in enumerate(results):
        sentences = split_sentences(result.get("text", ""))
        for sentence_position, sentence in enumerate(sentences):
            if len(sentence) < 40 or len(sentence) > 500:
                continue
            if sentence.count(". . .") > 1:
                continue

            sentence_tokens = tokenize(sentence)
            if not sentence_tokens:
                continue

            overlap = len(query_tokens.intersection(sentence_tokens))
            if overlap == 0:
                continue

            frequency = sum(
                sentence_tokens.count(token) for token in query_tokens
            )
            score = (
                overlap * 2.0
                + frequency * 0.25
                - result_position * 0.15
                - sentence_position * 0.01
            )
            candidates.append(
                (
                    score,
                    result_position,
                    sentence_position,
                    sentence,
                    result,
                )
            )

    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))

    selected = []
    seen = set()
    per_chunk = defaultdict(int)

    for _, _, _, sentence, result in candidates:
        normalized = normalize_for_match(sentence)
        if normalized in seen:
            continue
        if per_chunk[result["chunk_id"]] >= 2:
            continue

        selected.append((sentence, result))
        seen.add(normalized)
        per_chunk[result["chunk_id"]] += 1

        if len(selected) >= 3:
            break

    if not selected:
        for result in results[:1]:
            for sentence in split_sentences(result.get("text", "")):
                if 40 <= len(sentence) <= 500:
                    selected.append((sentence, result))
                    break

    return selected


def build_refusal(
    question: str,
    course_id: str,
    retrieval_mode: str,
    results: list[dict],
    timings: dict,
    generation_method: str,
    llm_model: str | None = None,
    issues: list[str] | None = None,
) -> dict:
    return {
        "question": question,
        "course_id": course_id,
        "retrieval_mode": retrieval_mode,
        "answer": (
            'I could not find enough evidence in the indexed course materials for '
            f"{course_id} to answer this question."
        ),
        "citations": [],
        "insufficient_evidence": True,
        "citations_valid": True,
        "citation_validation_issues": list(issues or []),
        "generation_method": generation_method,
        "llm_model": llm_model,
        "fallback_reason": None,
        "sources": results,
        "timings": timings or {},
    }


def extractive_answer(
    question: str,
    course_id: str,
    results: list[dict],
    retrieval_mode: str,
    timings: dict,
) -> dict:
    selected = select_extractive_sentences(question, results)
    if not selected:
        return build_refusal(
            question=question,
            course_id=course_id,
            retrieval_mode=retrieval_mode,
            results=results,
            timings=timings,
            generation_method="extractive_fallback",
        )

    answer_parts = []
    citations = []

    for sentence, result in selected:
        answer_parts.append(f"{sentence} {make_inline_marker(result)}")
        citations.append(
            {
                "chunk_id": result["chunk_id"],
                "doc_id": result["doc_id"],
                "page": result.get("page_start"),
                "quote": sentence,
            }
        )

    raw_answer = " ".join(answer_parts)
    cleaned_answer, valid_citations, issues = validate_citations(
        raw_answer,
        citations,
        results,
    )

    if not valid_citations:
        return build_refusal(
            question=question,
            course_id=course_id,
            retrieval_mode=retrieval_mode,
            results=results,
            timings=timings,
            generation_method="extractive_fallback",
            issues=issues,
        )

    return {
        "question": question,
        "course_id": course_id,
        "retrieval_mode": retrieval_mode,
        "answer": cleaned_answer,
        "citations": valid_citations,
        "insufficient_evidence": False,
        "citations_valid": len(issues) == 0,
        "citation_validation_issues": issues,
        "generation_method": "extractive_fallback",
        "llm_model": None,
        "fallback_reason": None,
        "sources": results,
        "timings": timings or {},
    }


def generate_grounded_answer(
    question: str,
    course_id: str,
    results: list[dict],
    retrieval_mode: str = "hybrid",
    timings: dict | None = None,
    use_llm: bool = True,
) -> dict:
    timings = timings or {}

    sufficient, gate_reason = evidence_is_sufficient(results, retrieval_mode)
    if not sufficient:
        result = build_refusal(
            question=question,
            course_id=course_id,
            retrieval_mode=retrieval_mode,
            results=results,
            timings=timings,
            generation_method="insufficient_evidence",
        )
        result["fallback_reason"] = gate_reason
        return result

    fallback_reason = None
    llm_issues = []

    if use_llm and get_llm_settings() is not None:
        try:
            parsed, llm_model = call_llm(question, course_id, results)

            if parse_bool(parsed.get("insufficient_evidence", False)):
                return build_refusal(
                    question=question,
                    course_id=course_id,
                    retrieval_mode=retrieval_mode,
                    results=results,
                    timings=timings,
                    generation_method="llm",
                    llm_model=llm_model,
                )

            answer = str(parsed.get("answer", "")).strip()
            if not answer:
                raise ValueError("LLM returned an empty answer")

            cleaned_answer, valid_citations, issues = validate_citations(
                answer,
                parsed.get("citations", []),
                results,
            )

            if not cleaned_answer:
                raise ValueError(
                    "LLM answer was empty after citation validation"
                )

            if not valid_citations:
                fallback_reason = "llm_returned_no_valid_citations"
                llm_issues = issues
            else:
                if not INLINE_CITATION_RE.search(cleaned_answer):
                    markers = []
                    for citation in valid_citations:
                        marker = make_inline_marker(citation)
                        if marker not in markers:
                            markers.append(marker)
                    if markers:
                        cleaned_answer = (
                            f"{cleaned_answer.rstrip()} {' '.join(markers)}"
                        )

                return {
                    "question": question,
                    "course_id": course_id,
                    "retrieval_mode": retrieval_mode,
                    "answer": cleaned_answer,
                    "citations": valid_citations,
                    "insufficient_evidence": False,
                    "citations_valid": len(issues) == 0,
                    "citation_validation_issues": issues,
                    "generation_method": "llm",
                    "llm_model": llm_model,
                    "fallback_reason": None,
                    "sources": results,
                    "timings": timings,
                }

        except Exception as exc:
            fallback_reason = f"llm_error:{type(exc).__name__}"
            llm_issues = [str(exc)[:300]]
    elif not use_llm:
        fallback_reason = "llm_disabled_by_flag"
    else:
        fallback_reason = "llm_not_configured"

    result = extractive_answer(
        question=question,
        course_id=course_id,
        results=results,
        retrieval_mode=retrieval_mode,
        timings=timings,
    )
    result["fallback_reason"] = fallback_reason
    result["citation_validation_issues"] = llm_issues + list(
        result.get("citation_validation_issues", [])
    )
    return result


def generate_answer(
    conn,
    course_id: str,
    question: str,
    top_k: int = 5,
    retrieval_mode: str = "hybrid",
    use_llm: bool = True,
) -> dict:
    if retrieval_mode == "hybrid":
        results, timings = search_hybrid(
            conn=conn,
            course_id=course_id,
            question=question,
            top_k=top_k,
        )
    elif retrieval_mode == "bm25":
        results, latency_ms = search_bm25(
            conn=conn,
            course_id=course_id,
            question=question,
            top_k=top_k,
        )
        timings = {
            "total_ms": latency_ms,
            "bm25_ms": latency_ms,
            "semantic_ms": 0.0,
        }
    elif retrieval_mode == "semantic":
        results, latency_ms = search_semantic(
            conn=conn,
            course_id=course_id,
            question=question,
            top_k=top_k,
        )
        timings = {
            "total_ms": latency_ms,
            "bm25_ms": 0.0,
            "semantic_ms": latency_ms,
        }
    else:
        raise ValueError(f"Unsupported retrieval mode: {retrieval_mode}")

    return generate_grounded_answer(
        question=question,
        course_id=course_id,
        results=results,
        retrieval_mode=retrieval_mode,
        timings=timings,
        use_llm=use_llm,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run grounded RAG question answering"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask_parser = subparsers.add_parser("ask", help="Ask a course question")
    ask_parser.add_argument("course_id")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--top-k", type=int, default=5)
    ask_parser.add_argument(
        "--retrieval",
        choices=["hybrid", "bm25", "semantic"],
        default="hybrid",
    )
    ask_parser.add_argument(
        "--extractive",
        action="store_true",
        help="Force extractive fallback without calling an LLM",
    )
    ask_parser.add_argument("--json", action="store_true")

    args = parser.parse_args()

    conn = connect()
    try:
        result = generate_answer(
            conn=conn,
            course_id=args.course_id,
            question=args.question,
            top_k=args.top_k,
            retrieval_mode=args.retrieval,
            use_llm=not args.extractive,
        )
    finally:
        conn.close()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    method = result.get("generation_method")
    model = result.get("llm_model")
    generation_text = method if not model else f"{method} ({model})"

    print(
        f"Course: {result['course_id']} | "
        f"Retrieval: {result['retrieval_mode']} | "
        f"Generation: {generation_text}"
    )
    if result.get("fallback_reason"):
        print(f"Fallback reason: {result['fallback_reason']}")
    print(f"Insufficient evidence: {result['insufficient_evidence']}")
    print(
        f"Citations valid: {result['citations_valid']} | "
        f"Validation issues: {len(result['citation_validation_issues'])}"
    )
    if result["citation_validation_issues"]:
        for issue in result["citation_validation_issues"]:
            print(f"  - {issue}")

    print("\nAnswer:")
    print(result["answer"])

    print("\nCitations:")
    if not result["citations"]:
        print("  (none)")
    for index, citation in enumerate(result["citations"], start=1):
        print(
            f"  {index}. [{citation['doc_id']} p. {citation['page']}] "
            f"{citation['chunk_id']}"
        )
        print(f"     {citation['quote'][:240]}")

    print("\nSources:")
    for index, source in enumerate(result["sources"], start=1):
        if source.get("rrf_score") is not None:
            score_text = f"rrf={source['rrf_score']:.6f}"
        else:
            score_text = f"score={source.get('score', 0.0):.4f}"
        print(
            f"  {index}. {source['chunk_id']} | "
            f"page {source.get('page_start')} | {score_text}"
        )


if __name__ == "__main__":
    main()
