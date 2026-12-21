def split_words(words: list[str], chunk_words: int, overlap_words: int) -> list[list[str]]:
    if chunk_words <= 0:
        raise ValueError("chunk_words must be positive")
    if overlap_words < 0:
        raise ValueError("overlap_words cannot be negative")
    if overlap_words >= chunk_words:
        raise ValueError("overlap_words must be smaller than chunk_words")

    if len(words) <= chunk_words:
        return [words]

    segments = []
    start = 0
    while start < len(words):
        end = min(start + chunk_words, len(words))
        segments.append(words[start:end])
        if end >= len(words):
            break
        start = end - overlap_words
    return segments


def build_chunks(
    pages: list[dict],
    doc_id: str,
    course_id: str,
    title: str,
    chunk_words: int = 650,
    overlap_words: int = 120,
    min_words: int = 40,
) -> list[dict]:
    chunks = []
    ordinal = 0

    for page in pages:
        page_number = page.get("page")
        section = page.get("section")
        text = (page.get("text") or "").strip()
        words = text.split()

        if len(words) < min_words:
            continue

        segments = split_words(words, chunk_words, overlap_words)

        for part_number, segment in enumerate(segments, start=1):
            chunk_text = " ".join(segment)

            if page_number is not None:
                chunk_id = f"{doc_id}_p{page_number}_c{part_number:02d}"
            else:
                chunk_id = f"{doc_id}_x{ordinal + 1:04d}"

            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "doc_id": doc_id,
                    "course_id": course_id,
                    "title": title,
                    "page_start": page_number,
                    "page_end": page_number,
                    "section": section,
                    "text": chunk_text,
                    "char_count": len(chunk_text),
                    "token_count": len(segment),
                    "ordinal": ordinal,
                }
            )
            ordinal += 1

    return chunks
