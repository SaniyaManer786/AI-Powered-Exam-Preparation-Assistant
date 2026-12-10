# Section B Provider Integration

## Purpose

Section B adds syllabus-based, non-PYQ practice questions to the existing Question Selection workflow. It uses the configured AI provider (Gemini Flash by default, with the shared cloud fallback chain) and the syllabus data already stored by Phase 3. Section A PYQ analysis remains unchanged.

The integration does not generate answers, use RAG/FAISS, or read PDFs again. Local Ollama remains available as an opt-in provider but is not required. Ollama models are never pulled automatically.

## Backend

New module: `backend/app/section_b/`

- `syllabus_context.py` resolves the selected subject to its indexed syllabus document, extracts unit titles and unit content, and ignores repeated page headers/noise.
- `ollama_client.py` is the optional local path: it checks `/api/tags`, verifies the configured model is already installed, and calls `/api/generate` with JSON output mode.
- `service.py` owns background jobs, provider selection, prompt construction, validation, grouping, priority assignment, and persistence. Cloud generation reuses `answer_generation/provider_client.py` so Gemini/Groq/Cloudflare fallback behaves the same as answer generation.
- `routes.py` exposes the authenticated Section B API.
- `schemas.py` defines request/response models.

### Endpoints

All endpoints require the existing session cookie.

- `POST /api/section-b/generate`
  - Starts a background generation job or returns an existing completed result.
  - Payload: `branchId`, `year`, `pattern`, `semester`, `subject`, optional `force`.
  - Long model work runs in a single-worker background executor, so the API response is not blocked.
- `GET /api/section-b/status`
  - Returns `not_started`, `queued`, `generating`, `validating`, `completed`, or `failed`, plus stage/error/model/count details.
- `GET /api/section-b/results`
  - Returns persisted completed questions for the current user and academic context.

### Database

`backend/app/database.py` adds:

- `section_b_runs`: one cached run per user and academic context, with status, stage, model, counts, error, and syllabus document reference.
- `section_b_questions`: generated questions with unit number, topic name, normalized text, marks, priority, source, model, and group key.

Completed runs are reused. A completed run is only regenerated when `force` is true; failed or interrupted runs can be retried.

### Generation Flow

1. Resolve the configured provider. With `EXAMPREP_SECTION_B_PROVIDER=gemini` (default), verify a cloud credential is configured and use the shared fallback client. With `EXAMPREP_SECTION_B_PROVIDER=ollama`, verify Ollama is reachable and the configured model is installed.
2. Load the selected subject's syllabus from `syllabus_documents`, `syllabus_subjects`, and `syllabus_document_text`.
3. Extract unit-wise syllabus content only for the selected subject, stopping at the next subject's `Course Contents`, textbooks, or resources section.
4. Load the current Section A result, if any, to identify covered PYQ topics.
5. Send one focused prompt per syllabus unit, sequentially, so the model returns the requested number of questions for every unit. The status stage reports the current unit.
6. Validate each JSON response against the extracted units and force the unit number to the unit being generated.
7. Remove questions that closely match Section A PYQs or duplicate each other.
8. Group semantically similar generated questions while preserving distinct concepts.
9. Assign priority from syllabus coverage and Section A overlap.
10. Persist the result and expose it through the status/results endpoints.

### Priority and Duplicate Rules

- `High`: the unit/topic has low Section A coverage or little/no matching PYQ evidence.
- `Medium`: partial coverage or a moderately similar PYQ exists.
- `Low`: the topic is already well represented by similar Section A questions.
- A generated question is dropped when its normalized similarity to a Section A PYQ reaches the duplicate threshold.
- Near-identical generated questions are also dropped. Similar but distinct questions keep the same group key.
- These priorities describe preparation coverage; they are not presented as verified PYQ frequency.

### Configuration

Add to `backend/.env` as needed:

```env
EXAMPREP_SECTION_B_PROVIDER=gemini
EXAMPREP_SECTION_B_QUESTIONS_PER_UNIT=2
EXAMPREP_SECTION_B_DUPLICATE_THRESHOLD=0.78
EXAMPREP_SECTION_B_GROUP_THRESHOLD=0.58
```

Cloud mode uses the existing `EXAMPREP_GEMINI_*`, `EXAMPREP_GROQ_*`, and `EXAMPREP_CLOUDFLARE_*` settings. To use local Ollama instead, set `EXAMPREP_SECTION_B_PROVIDER=ollama` and optionally configure:

```env
EXAMPREP_OLLAMA_HOST=http://localhost:11434
EXAMPREP_OLLAMA_MODEL=qwen3.5:4b
EXAMPREP_OLLAMA_TIMEOUT_SECONDS=300
EXAMPREP_OLLAMA_NUM_CTX=8192
EXAMPREP_OLLAMA_NUM_PREDICT=2400
EXAMPREP_OLLAMA_TEMPERATURE=0.35
```

The application never pulls a missing Ollama model. If the model is absent, the run fails with a clear status error.

## Frontend

- `frontend/src/app/sectionBApi.js` wraps the new endpoints.
- `frontend/src/pages/QuestionsPage.jsx` loads cached status/results, starts generation the first time Section B is opened, polls while running, and shows loading, progress, success, and error states.
- `frontend/src/components/questions/QuestionTable.jsx` shows Section B unit, topic, source, marks, and priority while preserving Section A frequency display.
- Selection stays independent by ID prefix (`A-` and `B-`), and existing Select All/Priority controls operate on the active section.

## Verification

- Backend syntax: `python -m compileall -q backend/app backend/main.py`
- Backend tests: `python -m unittest discover -s tests` from `backend`
- Frontend build: `npm run build` from `frontend`
- Cloud smoke test: generate Deep Learning Section B with the configured provider and confirm the run status/model reports Gemini (or the fallback provider used).
- Optional local model check: `ollama list` should include `qwen3.5:4b` when `EXAMPREP_SECTION_B_PROVIDER=ollama`.
