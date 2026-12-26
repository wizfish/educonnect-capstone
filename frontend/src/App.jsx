import { useEffect, useMemo, useState } from "react";

async function apiFetch(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (data && data.detail) {
        detail =
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail);
      }
    } catch {}
    throw new Error(detail);
  }

  return response.json();
}

function snippet(text, maxLength = 320) {
  if (!text) return "";
  const compact = text.replace(/\s+/g, " ").trim();
  if (compact.length <= maxLength) return compact;
  return `${compact.slice(0, maxLength).trim()}...`;
}

function SourceCard({ source, index, selected, onSelect }) {
  const isHybrid =
    source.rrf_score !== null && source.rrf_score !== undefined;
  const scoreLabel = isHybrid
    ? `RRF ${Number(source.rrf_score).toFixed(4)}`
    : `Score ${Number(source.score || 0).toFixed(4)}`;

  return (
    <article
      id={`source-${source.chunk_id}`}
      className={`source-card ${selected ? "selected" : ""}`}
      onClick={() => onSelect(source.chunk_id)}
    >
      <div className="source-topline">
        <span className="source-rank">#{source.rank ?? index + 1}</span>
        <span className="source-page">
          {source.doc_id} - page {source.page_start ?? "-"}
        </span>
        <span className="source-score">{scoreLabel}</span>
      </div>

      <h4>{source.title}</h4>

      <div className="source-meta">
        <code>{source.chunk_id}</code>
        {source.bm25_rank !== null && source.bm25_rank !== undefined && (
          <span>BM25 #{source.bm25_rank}</span>
        )}
        {source.semantic_rank !== null &&
          source.semantic_rank !== undefined && (
            <span>Semantic #{source.semantic_rank}</span>
          )}
      </div>

      <p className="source-excerpt">{snippet(source.text)}</p>

      <details onClick={(event) => event.stopPropagation()}>
        <summary>View full passage</summary>
        <p className="source-full">{source.text}</p>
      </details>
    </article>
  );
}

const SUGGESTIONS = {
  SE101: [
    "What is black box testing?",
    "What is requirements engineering?",
    "What is software architecture?",
  ],
  HIST102: [
    "What are the sources of Ethiopian history?",
    "Why is history important for society?",
    "What is historiography?",
  ],
};

function getDocumentReviewStatus(documents) {
  if (!documents.length) return null;

  const pending = documents.some((document) => {
    const value = (document.approved_by || '').trim().toLowerCase();
    return !value || value === 'pending';
  });
  if (pending) {
    return {
      label: 'Source review: pending lecturer approval',
      tone: 'pending',
    };
  }

  const reviewers = [
    ...new Set(
      documents
        .map((document) => (document.approved_by || '').trim())
        .filter(Boolean)
    ),
  ];
  if (
    reviewers.length > 0 &&
    reviewers.every((value) => ['approved', 'yes'].includes(value.toLowerCase()))
  ) {
    return { label: 'Source review: lecturer approved', tone: 'approved' };
  }

  return {
    label: `Source review: ${reviewers.join(', ') || 'status unavailable'}`,
    tone: 'neutral',
  };
}

export default function App() {
  const [courses, setCourses] = useState([]);
  const [courseId, setCourseId] = useState("");
  const [documents, setDocuments] = useState([]);
  const [action, setAction] = useState("ask");
  const [searchMode, setSearchMode] = useState("hybrid");
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [bootLoading, setBootLoading] = useState(true);
  const [error, setError] = useState("");
  const [answerResult, setAnswerResult] = useState(null);
  const [searchResult, setSearchResult] = useState(null);
  const [selectedChunkId, setSelectedChunkId] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadCourses() {
      try {
        setBootLoading(true);
        const data = await apiFetch("/api/courses");
        if (cancelled) return;

        const loaded = data.courses || [];
        setCourses(loaded);

        const preferred =
          loaded.find((course) => course.course_id === "SE101") ||
          loaded[0];
        if (preferred) setCourseId(preferred.course_id);
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setBootLoading(false);
      }
    }

    loadCourses();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!courseId) return;
    let cancelled = false;

    setDocuments([]);
    setAnswerResult(null);
    setSearchResult(null);
    setSelectedChunkId("");

    apiFetch(`/api/courses/${encodeURIComponent(courseId)}/documents`)
      .then((data) => {
        if (!cancelled) setDocuments(data.documents || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });

    return () => {
      cancelled = true;
    };
  }, [courseId]);

  const selectedCourse = useMemo(
    () => courses.find((course) => course.course_id === courseId),
    [courses, courseId]
  );
  const reviewStatus = useMemo(
    () => getDocumentReviewStatus(documents),
    [documents]
  );

  const sources = answerResult?.sources || searchResult?.results || [];
  const citations = answerResult?.citations || [];
  const selectedCitation = citations.find(
    (citation) => citation.chunk_id === selectedChunkId
  );
  const suggestions = SUGGESTIONS[courseId] || [];

  async function handleSubmit(event) {
    event.preventDefault();
    const text = question.trim();

    if (!text) {
      setError("Please enter a question first.");
      return;
    }

    setLoading(true);
    setError("");
    setAnswerResult(null);
    setSearchResult(null);
    setSelectedChunkId("");

    try {
      if (action === "ask") {
        const data = await apiFetch("/api/ask", {
          method: "POST",
          body: JSON.stringify({
            course_id: courseId,
            question: text,
            top_k: 5,
          }),
        });
        setAnswerResult(data);
      } else {
        const data = await apiFetch("/api/search", {
          method: "POST",
          body: JSON.stringify({
            course_id: courseId,
            query: text,
            mode: searchMode,
            top_k: 5,
          }),
        });
        setSearchResult(data);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleCitationClick(citation) {
    setSelectedChunkId(citation.chunk_id);
    const element = document.getElementById(
      `source-${citation.chunk_id}`
    );
    if (element) {
      element.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }

  function switchAction(nextAction) {
    setAction(nextAction);
    setAnswerResult(null);
    setSearchResult(null);
    setSelectedChunkId("");
    setError("");
  }

  return (
    <div className="app-shell">
      <header className="hero">
        <div>
          <div className="eyebrow">Course-Specific Academic Assistant</div>
          <h1>EduConnect</h1>
          <p className="hero-subtitle">
            Hybrid retrieval and citation-checked answers from indexed course materials.
          </p>
        </div>
        <div className="hero-badge">Hybrid RRF + RAG</div>
      </header>

      <main>
        <section className="control-panel" aria-label="Question controls">
          <div className="field-row">
            <label className="field">
              <span>Course</span>
              <select
                value={courseId}
                onChange={(event) => setCourseId(event.target.value)}
                disabled={bootLoading || loading}
              >
                {courses.map((course) => (
                  <option key={course.course_id} value={course.course_id}>
                    {course.course_id} - {course.title}
                  </option>
                ))}
              </select>
            </label>

            <div className="mode-block">
              <span className="field-label">Mode</span>
              <div className="segmented-control">
                <button
                  type="button"
                  className={action === "ask" ? "active" : ""}
                  onClick={() => switchAction("ask")}
                  disabled={loading}
                >
                  Grounded answer
                </button>
                <button
                  type="button"
                  className={action === "search" ? "active" : ""}
                  onClick={() => switchAction("search")}
                  disabled={loading}
                >
                  Search only
                </button>
              </div>
            </div>
          </div>

          {action === "search" && (
            <div className="retrieval-mode-row">
              <span className="field-label">Retrieval method</span>
              <div className="segmented-control compact">
                {["hybrid", "bm25", "semantic"].map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    className={searchMode === mode ? "active" : ""}
                    onClick={() => setSearchMode(mode)}
                    disabled={loading}
                  >
                    {mode === "bm25"
                      ? "BM25"
                      : mode === "semantic"
                      ? "Semantic"
                      : "Hybrid"}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="course-info">
            {selectedCourse ? (
              <>
                <span>{selectedCourse.document_count} document(s)</span>
                <span>{selectedCourse.chunk_count} indexed passages</span>
              </>
            ) : (
              <span>Loading course information...</span>
            )}
            {documents[0] && (
              <span>
                Source: {documents[0].title} ({documents[0].page_count} pages)
              </span>
            )}
            {reviewStatus && (
              <span className={`review-status ${reviewStatus.tone}`}>
                {reviewStatus.label}
              </span>
            )}
          </div>

          <form onSubmit={handleSubmit} className="question-form">
            <label className="sr-only" htmlFor="question-input">
              Question
            </label>
            <textarea
              id="question-input"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={
                action === "ask"
                  ? "Ask a question from the selected course materials..."
                  : "Enter a keyword or question to search the course materials..."
              }
              rows={3}
              disabled={loading || !courseId}
            />

            <div className="form-footer">
              <span className="helper-text">
                {action === "ask"
                  ? "Answers use hybrid retrieval and refuse when the evidence is weak."
                  : "Search returns the top passages with retrieval scores and page references."}
              </span>
              <button
                type="submit"
                className="primary-button"
                disabled={loading || !courseId}
              >
                {loading
                  ? "Working..."
                  : action === "ask"
                  ? "Ask EduConnect"
                  : "Search"}
              </button>
            </div>
          </form>

          {suggestions.length > 0 &&
            !loading &&
            !answerResult &&
            !searchResult && (
              <div className="suggestions">
                <span>Try:</span>
                {suggestions.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => setQuestion(suggestion)}
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            )}
        </section>

        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}

        {loading && (
          <div className="loading-card">
            Retrieving course evidence
            {action === "ask" ? " and generating an answer" : ""}...
          </div>
        )}

        {answerResult && (
          <section className="answer-card" aria-label="Grounded answer">
            <div className="answer-header">
              <h2>Answer</h2>
              <div className="badge-row">
                <span
                  className={`status-badge ${
                    answerResult.insufficient_evidence
                      ? "warning"
                      : "success"
                  }`}
                >
                  {answerResult.insufficient_evidence
                    ? "Insufficient evidence"
                    : answerResult.generation_method === "llm"
                    ? "LLM grounded"
                    : "Extractive fallback"}
                </span>
                <span
                  className={`status-badge ${
                    answerResult.citations_valid ? "success" : "warning"
                  }`}
                >
                  {answerResult.citations_valid
                    ? "Citations validated"
                    : "Citation issues"}
                </span>
                {answerResult.llm_model && (
                  <span className="status-badge neutral">
                    {answerResult.llm_model}
                  </span>
                )}
              </div>
            </div>

            <p className="answer-text">{answerResult.answer}</p>

            {citations.length > 0 && (
              <div className="citations-block">
                <div className="section-label">References</div>
                <div className="citation-list">
                  {citations.map((citation) => (
                    <button
                      key={`${citation.chunk_id}-${citation.page}-${citation.quote}`}
                      type="button"
                      className={`citation-chip ${
                        selectedChunkId === citation.chunk_id
                          ? "active"
                          : ""
                      }`}
                      title={citation.quote}
                      onClick={() => handleCitationClick(citation)}
                    >
                      {citation.doc_id} p. {citation.page}
                    </button>
                  ))}
                </div>

                {selectedCitation && (
                  <blockquote className="selected-quote">
                    "{selectedCitation.quote}"
                    <span> - {selectedCitation.chunk_id}</span>
                  </blockquote>
                )}
              </div>
            )}

            {answerResult.citation_validation_issues?.length > 0 && (
              <div className="validation-box">
                <strong>Validation notes</strong>
                <ul>
                  {answerResult.citation_validation_issues.map(
                    (issue, index) => (
                      <li key={`${issue}-${index}`}>{issue}</li>
                    )
                  )}
                </ul>
              </div>
            )}
          </section>
        )}

        {searchResult && (
          <section className="search-summary" aria-label="Search summary">
            <div>
              <strong>
                {searchResult.results.length} passages retrieved
              </strong>
              <span>
                {searchResult.mode.toUpperCase()} search in{" "}
                {searchResult.course_id}
              </span>
            </div>
            <span className="latency-pill">
              {Number(searchResult.latency_ms).toFixed(1)} ms
            </span>
          </section>
        )}

        {sources.length > 0 && (
          <section
            className="sources-section"
            aria-label="Retrieved sources"
          >
            <div className="section-heading">
              <h2>Retrieved sources</h2>
              <span>{sources.length} passages</span>
            </div>

            <div className="sources-list">
              {sources.map((source, index) => (
                <SourceCard
                  key={source.chunk_id}
                  source={source}
                  index={index}
                  selected={selectedChunkId === source.chunk_id}
                  onSelect={setSelectedChunkId}
                />
              ))}
            </div>
          </section>
        )}

        {!loading && !answerResult && !searchResult && !error && (
          <section className="empty-state">
            <h2>Ask from your course materials</h2>
            <p>
              Select a course, ask a question, and EduConnect will retrieve
              relevant passages with hybrid search and produce a cited answer.
            </p>
          </section>
        )}
      </main>

      <footer className="footer-note">
        EduConnect indexes only the uploaded and indexed materials for the selected
        course. It is an academic retrieval and question-answering
        prototype, not a general chatbot.
      </footer>
    </div>
  );
}

