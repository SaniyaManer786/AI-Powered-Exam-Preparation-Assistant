# Phase 4 — PYQ Analysis Engine

## Scope

Phase 4 adds a local, deterministic PYQ analysis engine for **Section A only**.
It reuses the PDF text extracted during Phase 3 and produces grouped question
variations with frequency and priority.

Out of scope: Section B, Non-PYQ generation, LLM/Ollama, RAG, FAISS,
answer generation, PDF generation, and semantic-vector models.

## Implementation Summary

### Question extraction and normalization

`backend/app/pyq_analysis/extractor.py`:

- Splits Phase 3 text using the existing `--- Page N ---` page markers.
- Detects common formats: `Q1`, `Q.1`, `Question 1`, `1.`, `1)`, and
  subparts such as `Q1(a)`, `Q1) a)`, and `b)`.
- Extracts marks from `[8]`, `(8)`, `8 marks`, and `marks: 8`.
- Removes instruction/boilerplate text such as "Answer Q.1 or Q.2",
  "Assume suitable data", "Neat diagrams must be drawn", page headers,
  seat numbers, P.T.O. markers, and print/address artifacts.
- Flags short or uncertain questions and missing marks.
- Builds a stable per-document `question_key` to prevent duplicate rows.

`backend/app/pyq_analysis/similarity.py`:

- Lowercases text, normalizes punctuation, and canonicalizes common question
  verbs.
- Applies lightweight stemming and stop-word removal.
- Scores similarity using weighted token Jaccard plus `difflib.SequenceMatcher`.
- Uses the configurable similarity threshold, default `0.55`.

### Grouping, frequency, and priority

`backend/app/pyq_analysis/service.py`:

- Loads eligible subject documents from the Phase 3 ingestion service.
- Deduplicates by file hash through `list_subject_documents()`.
- Excludes failed/no-text documents from the eligible-paper denominator.
- Groups each question against the closest existing group when the similarity
  score meets the threshold.
- Calculates frequency as:

  `distinct papers containing the group / eligible analysed papers * 100`

- Uses distinct paper/document IDs, so repeated questions inside one paper do
  not inflate frequency.
- Selects the highest-mark variation as the representative question.
- Keeps every source reference and variation.

`backend/app/pyq_analysis/priority.py`:

| Priority | Default rule |
| --- | --- |
| High | frequency >= 20% |
| Medium | frequency >= 10% and < 20% |
| Low | frequency > 0% and < 10% |
| Not Found | frequency = 0% |

Thresholds are configurable with:

- `EXAMPREP_SIMILARITY_THRESHOLD` (default `0.55`)
- `EXAMPREP_PRIORITY_HIGH_MIN` (default `20`)
- `EXAMPREP_PRIORITY_MEDIUM_MIN` (default `10`)
- `EXAMPREP_PRIORITY_LOW_MIN` (default `0`)

### Persistence

Additive tables in `backend/app/database.py`:

- `pyq_analysis_runs`
- `pyq_questions`
- `pyq_question_groups`
- `pyq_question_group_links`

Repeated analysis for the same user and academic context updates the same run,
rebuilds groups, and does not duplicate question or link records.

### Authenticated APIs

`backend/app/pyq_analysis/routes.py`:

- `POST /api/pyq-analysis/run`
- `GET /api/pyq-analysis/results`
- `GET /api/pyq-analysis/status`

All endpoints require the existing authenticated session.

### Frontend integration

- `frontend/src/app/pyqAnalysisApi.js` wraps the analysis endpoints.
- `AcademicDetailsPage` clears stale analysis when the academic selection
  changes.
- `PyqAnalysisPage` runs the real analysis instead of simulated progress.
- `QuestionsPage` renders actual grouped Section A results with real marks,
  frequency, priority, and source paper labels.
- Section B remains empty and out of scope.

## Verification

Backend Phase 4 tests (`backend/tests/test_phase4_pyq_analysis.py`) cover:

- question formats, subparts, pages, marks, and instruction filtering
- similarity grouping and normalization
- priority thresholds
- authenticated access
- grouping, frequency, failed/OCR reporting
- repeated-analysis idempotency
- missing-result and not-started status behavior

Full backend suite: **19 tests passed**.

Frontend: `npm run lint` completed with only the existing Academic Details
set-state warnings; `npm run build` completed successfully.

### Limited real-data sample

A temporary copy of the live database was used to avoid changing production
data. Subject: `IT / BE / 2019 Pattern / Semester 7 / Deep Learning`.

- Candidate papers: 13
- Eligible papers: 13
- Successfully analysed: 11
- Partially analysed: 2
- Failed: 0
- OCR required: 0
- Extracted questions: 198
- Groups: 131
- Highest frequency in this sample: 30.8% (High under current thresholds)

The sample confirmed extraction, grouping, persistence, and frequency/priority
calculation on real Phase 3 text.

## Known Limitations

- Extraction is heuristic and may miss unusual question layouts or marks.
- Scanned/OCR-required papers are reported but not OCR-processed.
- Similarity uses lexical matching, not semantic embeddings.
- Section B and syllabus-coverage question generation are intentionally not
  implemented in this phase.
