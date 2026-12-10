# Phase 3 — Syllabus and PYQ Ingestion

## 1. Scope

Phase 3 ingests the existing local SPPU syllabus and previous-year-question
(PYQ) PDFs into SQLite and exposes the resulting academic catalog to the
existing Academic Details screen.

Implemented in this phase:

- Additive SQLite schema for syllabus and PYQ documents, extracted text and
  syllabus subjects.
- Read-only discovery of the existing source folders.
- SHA-256 hashing and idempotent, incremental ingestion.
- PyMuPDF text extraction and extraction-status reporting.
- Page-wise extracted text storage.
- Authenticated ingestion and academic-catalog APIs.
- Syllabus-driven Branch / Year / Pattern / Semester / Subject dropdowns.
- Automated backend tests and frontend lint/build verification.
- Actual local ingestion of all supplied syllabus PDFs and PYQ PDFs.

Not implemented in this phase: question extraction, similarity, clustering,
frequency analysis, syllabus-gap analysis, RAG, FAISS, Ollama, answer
generation and PDF generation. Those remain later phases.

## 2. Source Data Safety

The original `Syllabus/` and `University Question Papers/` folders are read
only. No source PDF was renamed, moved, modified or deleted. The 3
`.crdownload` items under `Syllabus/` are ignored because they are not PDFs.

## 3. Configuration

Added to `backend/app/config.py`:

- `EXAMPREP_SYLLABUS_DIR` — defaults to `<project root>/Syllabus`.
- `EXAMPREP_PYQ_DIR` — defaults to `<project root>/University Question Papers`.

Existing `EXAMPREP_DB_PATH`, session and CORS settings are unchanged.

## 4. Database Schema

All changes are additive in `backend/app/database.py`; Phase 1 and Phase 2
tables and data are preserved.

### `syllabus_documents`

One row per syllabus PDF:

- `id`, `source_path`, `relative_path` (unique), `file_name`, `file_hash`,
  `file_size`
- `branch_id`, `branch_label`, `academic_year`, `pattern`, `semester_scope`
- `page_count`, `text_char_count`, `subject_count`
- `extraction_status`, `extraction_error`, `requires_ocr`
- `ingested_at`, `updated_at`

Indexed by `(branch_id, academic_year, pattern, extraction_status)`.

### `syllabus_document_text`

One extracted-text row per syllabus document, linked by
`syllabus_document_id` with `ON DELETE CASCADE`.

### `syllabus_subjects`

Validated catalog subjects:

- `id`, `syllabus_document_id`
- `branch_id`, `branch_label`, `academic_year`, `pattern`, `semester`
- `course_code`, `subject_name`, `normalized_subject`
- `source` (`code-text`, `table` or `text`)
- `created_at`
- Unique on `(syllabus_document_id, semester, normalized_subject)`.

Indexed by `(branch_id, academic_year, pattern, semester)`.

### `pyq_documents`

One row per PYQ PDF with source metadata, file hash/size, subject and paper
label, extraction status, page/text counts and timestamps.

Indexed by `(branch_id, academic_year, pattern, normalized_subject)`.

### `pyq_document_text`

One extracted-text row per PYQ document, linked by `pyq_document_id` with
`ON DELETE CASCADE`.

## 5. Discovery and Metadata Rules

- Branch and year come from the source folder hierarchy where possible.
- Pattern is read from folder/file names, with a fallback to the PDF text
  when no pattern is present in the path.
- PYQ subject comes from the subject folder; the paper label comes from the
  PDF file name.
- Invalid `.crdownload` files are never treated as PDFs.
- Unknown branches (for example Honors and MBA) are stored as PYQ metadata
  but do not create academic catalog options because they have no syllabus
  document.
- SHA-256 is used to detect unchanged files. A second ingestion run skips
  unchanged rows without re-extracting them.

## 6. Extraction Strategy

PyMuPDF is the only extraction dependency. OCR is not installed or invoked.

Statuses:

- `extracted` — usable text was obtained.
- `partial` — limited text was obtained.
- `requires_ocr` — little or no text was found.
- `failed` — the PDF could not be opened/extracted, or no valid syllabus
  subjects could be parsed.

No scanned PDF is silently reported as successfully parsed.

### Syllabus subject parsing

The parser is hybrid:

1. Parse normal text course-code lines (`code: subject name`), normalizing
   and validating candidates.
2. Use table-aware extraction when code-text parsing is insufficient,
   especially for ELECTRONICS & COMP SE and ROBOTICS BE/TE.
3. Restrict semester values to the selected year:
   FE → Semesters 1/2, SE → 3/4, TE → 5/6, BE → 7/8.
4. Reject headings, lab/audit/seminar/internship/project rows, reference-book
   fragments, ISBN fragments and other non-theory noise.
5. Never fabricate a subject name or course code.

A full-corpus table extraction was intentionally avoided because PyMuPDF table
detection is very slow on some large PDFs. The implemented adaptive flow reads
text first and only falls back to tables for documents with insufficient
code-text subjects.

## 7. Actual Syllabus Inventory and Ingestion Result

Verified inventory: 31 items, 28 PDFs, 3 `.crdownload` files.

The 28 PDFs were ingested into `database/examprep.db`:

- `discovered`: 28
- `ingested`: 28
- `failed`: 0
- `requires_ocr`: 0
- resulting syllabus documents: 28
- resulting syllabus subject rows: 309

A repeat run skipped all 28 files:

- `ingested`: 0
- `skipped`: 28

Catalog availability (from valid syllabus data only):

| Branch | Years |
| --- | --- |
| AIDs | SE, TE, BE |
| AIML | TE |
| CIVIL | SE, TE, BE |
| COMP | SE, TE, BE |
| ELECTRICAL | SE, TE, BE |
| ELECTRONICS & COMP | SE, TE |
| ENTC | SE, TE, BE |
| FE | FE |
| IT | SE, TE, BE |
| MECH | SE, TE, BE |
| ROBOTICS | SE, TE, BE |

The catalog does not add years for branches that only have PYQs. AIML BE/SE
and ELECTRONICS & COMP BE therefore do not appear in the Year dropdown.

## 8. Actual PYQ Ingestion Result

Verified inventory: 8,158 PDFs, approximately 1.38 GB.

Full ingestion result:

- `discovered`: 8,158
- `ingested`: 8,158
- `unique_papers`: 7,966
- `duplicate_copies`: 192
- `failed`: 1
- `requires_ocr`: 179
- extraction statuses: 7,908 `extracted`, 70 `partial`, 179 `requires_ocr`,
  1 `failed`
- `unresolved_metadata`: 0
- `pattern_missing`: 256
- `missing_source`: 0
- elapsed time: approximately 369 seconds

The one failure is an unreadable/corrupt PDF:

```text
Honors Course/TE/Embedded Systems & Internet of Things/May_Jun_2025.pdf
```

It is recorded as `failed` with the PyMuPDF open error. It is not treated as
successful.

A repeat run skipped all 8,158 files in approximately 14 seconds, confirming
idempotent incremental behavior.

PYQ-only branches/years (for example MBA, Honors, and ME-level PYQs) are stored
but do not create syllabus-driven catalog years. Within a branch/year/pattern
that already has syllabus data, source subject folders that cannot be safely
mapped to a syllabus subject are exposed as PYQ-only subjects marked
`hasSyllabus: false`. PYQ paper counts are matched by branch, year, pattern and
the conservative subject resolver described in section 14.

## 9. APIs

All endpoints require the Phase 1 HTTP-only session cookie. Catalog dropdowns
therefore never query an unauthenticated corpus.

### Ingestion

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/ingestion/syllabus?force=false` | Ingest/refresh syllabus PDFs. |
| POST | `/api/ingestion/pyq?force=false` | Ingest/refresh PYQ PDFs. |
| POST | `/api/ingestion/all?force=false` | Run both ingestion jobs. |
| GET | `/api/ingestion/status` | Summary counts and availability flags. |

### Academic catalog

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/catalog/branches` | Branches with valid syllabus subjects. |
| GET | `/api/catalog/years?branchId=` | Years available for that branch in syllabus data. |
| GET | `/api/catalog/patterns?branchId=&year=` | Patterns available for that branch/year. |
| GET | `/api/catalog/semesters?branchId=&year=&pattern=` | Semesters for that selection. |
| GET | `/api/catalog/subjects?branchId=&year=&pattern=&semester=` | Subjects with separate PYQ paper counts; includes PYQ-only subjects marked `hasSyllabus: false`. |
| GET | `/api/catalog/subject-documents?branchId=&year=&pattern=&subject=` | Unique PYQ documents available for one subject. |
| GET | `/api/catalog/reconciliation` | Full-corpus matching/reconciliation counts. |

`backend/main.py` registers the new router alongside the existing auth and
academic routers.

## 10. Frontend Integration

- Added `frontend/src/app/catalogApi.js`.
- Increased the API timeout from 10 s to 30 s for ingestion/catalog requests.
- `AcademicDetailsPage.jsx` now loads branches, years, patterns, semesters and
  subjects from the catalog APIs, with loading/error states.
- A branch/year/pattern change clears dependent selections.
- The selected subject panel shows the actual matched PYQ paper count.
- PYQ-only subject options are labeled `(PYQ only)`, and the selected panel
  explains that those papers are available for PYQ analysis without a parsed
  syllabus entry.
- Existing profile save/update behavior from Phase 2 is unchanged.
- Existing visual design and routes are preserved.

## 11. Verification

Backend:

```powershell
cd backend
python -m compileall -q app
python -m unittest discover -s tests -p "test_*.py" -v
```

Result: 13 tests passed, including Phase 1/2 regression tests, Phase 3
ingestion/catalog/idempotency/auth tests, the reconciliation tests, and the
PYQ-only subject/document/reconciliation-endpoint test.

Frontend:

```powershell
cd frontend
npm run lint
npm run build
```

Result: lint completed with React hook warnings only (no errors); production
build succeeded. Vite reported the existing large-chunk warning.

Tests use temporary databases and restore environment variables after the
Phase 3 test class, so Phase 2 tests are not affected by Phase 3 settings.

## 12. Known Issues and Pending Work

- OCR dependency is unavailable (`pytesseract`/Tesseract not installed).
  Scanned PDFs are reported as `requires_ocr`; no OCR text is produced.
- One corrupt Honors PYQ is recorded as failed.
- PYQ patterns are missing for 256 rows: 251 Honors rows (outside the syllabus
  catalog) and 5 ELECTRONICS & COMP rows. Syllabus catalog patterns are
  complete after text fallback.
- Subject parsing is validated against real documents but is heuristic.
  Some optional/audit/reference-adjacent entries may still require manual
  review in later phases.
- All 8,158 PYQ PDFs are stored. Inside catalog groups, 717 rows / 716 unique
  papers are not mapped to a syllabus subject; they represent 97 source subject
  folders (95 distinct names) across 19 groups and are exposed as PYQ-only
  subjects within those eligible groups. A further 5,509 rows / 5,459 unique
  papers belong to source-only groups. See section 14 for the exact
  reconciliation; these files are never silently merged or deleted.
- Equipment/reference extraction, syllabus unit/topic extraction, question
  extraction, similarity, clustering, frequency and priority are Phase 4+
  work and are intentionally not implemented.
- The existing demo PYQ-analysis screens still use illustrative local data;
  real analysis begins in the later PYQ-analysis phase.

## 13. Commands Used

```powershell
# Apply additive schema without starting the server
cd backend
python -m app.database

# Ingest everything through the service layer
python -c "from app.ingestion.service import ingest_all; print(ingest_all())"

# Or call the authenticated APIs while the backend is running
# POST /api/ingestion/all
```

Start locally as documented in the README. The database remains at
`database/examprep.db` and is not recreated.

## 14. Complete PYQ Dataset Reconciliation and Count Correction

### Root cause

The original catalog count required an exact normalized subject string. The
real corpus contains ampersands, elective suffixes and indexes, punctuation,
Roman numerals, plurals, abbreviations and typos. For example:

- Syllabus: `Information Storage and Retrieval`
- PYQ folder: `Information & Storage Retrieval`
- Old normalized comparison: `information storage and retrieval` versus
  `information and storage retrieval` -> no match -> `0`

The same failure affected other subjects even when the PDFs were already
ingested successfully. Two additional matcher gaps surfaced during the
all-branch audit:

- Combined syllabus labels such as
  `Basic Electrical Engineering / Basic Electronics Engineering` and
  `Engineering Physics / Engineering Chemistry` were not considered when the
  source folder named only one side of the pair.
- Repeated tokens in compact/sorted keys (for example
  `Virtual Reality & Augmented Reality`) could produce keys that differed from
  the equivalent syllabus variant even though the normalized words matched.

### Matching and counting fix

Centralized matching now lives in
`backend/app/ingestion/metadata.py`:

- Normalizes case, ampersands and punctuation.
- Removes elective markers and elective suffixes such as `Ele III`,
  `Elective I-` and `_Ele-II`, while preserving subject names.
- Applies controlled token expansions such as `comp -> computer`,
  `ele -> electrical`, `engg -> engineering`, `mgt -> management`,
  `insta -> installation` and `main -> maintenance`.
- Applies simple plural normalization (`Systems` / `System`).
- Builds normalized, spaced, compact, sorted-token and explicit alias keys.
- Deduplicates repeated tokens before building compact/match-key sets.
- Expands combined `A / B` syllabus names into variants so a source folder
  naming either side of the pair can match safely.
- Uses explicit aliases for known source/syllabus variants, including
  `Data Structures & Algorithms`, `Object Oriented Programming (OOP)`,
  `Power System - II`, `Comp. Aided Design of Ele. Machines`,
  `Electrical Insta, Design & Condition Based Main`,
  `Material Science & Engg. Metallurgy` and typo variants already audited.
- Falls back to fuzzy matching only at `>= 0.90` similarity with a `0.02`
  margin over the second candidate.
- Rejects unsafe fuzzy matches with conflicting Honors status, conflicting
  trailing Roman/number indexes (for example Mathematics II vs III), or
  confusable subject tokens (for example Electrical vs Electronics,
  Physics vs Chemistry).

`list_catalog_subjects` now resolves each PYQ source subject in the selected
branch/year/pattern against all syllabus subject names in that group and counts
`COUNT(DISTINCT file_hash)`. Source subjects that cannot be safely mapped are
included as PYQ-only entries with `source: "pyq"`, `hasSyllabus: false` and the
original `sourceSubject`. `list_subject_documents` returns the unique documents
for a subject, and `get_catalog_reconciliation` exposes the full-corpus counts.
Failed and `requires_ocr` papers remain counted as available because they are
still valid PDFs. Duplicate copies are not double counted. Ingestion summaries
and `/api/ingestion/status` now expose `unique_papers`, `duplicate_copies`,
`extracted`, `partial`, `unresolved_metadata`, `pattern_missing` and
`missing_source`.

### Verified result for the reported example

`IT -> BE -> 2019 Pattern -> Semester 7 -> Information Storage and Retrieval`
now returns `13`, matching the 13 unique PDFs in:

```text
University Question Papers/IT Engineering/BE/2019 Pattern/Information & Storage Retrieval/
```

No source folder was renamed, moved, modified or deleted.

### Full-corpus reconciliation

Current live database/source status:

| Metric | Value |
| --- | ---: |
| Source PDFs / database rows | 8,158 |
| Unique SHA-256 papers | 7,966 |
| Duplicate copies | 192 |
| Extracted | 7,908 |
| Partial | 70 |
| Requires OCR | 179 |
| Failed | 1 |
| Missing source files | 0 |

Catalog-group matching after the fix:

| Category | Rows | Unique papers |
| --- | ---: | ---: |
| PYQ rows in a branch/year/pattern that has syllabus data | 2,649 | 2,600 |
| Matched to a syllabus subject | 1,932 | 1,890 |
| Unmatched source subject folders in those groups (PYQ-only) | 717 | 716 |
| Rows outside the 28 syllabus catalog groups | 5,509 | 5,459 |

The 717 unmatched rows inside catalog groups represent 97 source subject
folders (95 distinct folder names) across 19 groups. They are overwhelmingly
elective folders (for example `Mobile Computing - Ele III`), Honors folders,
source subjects absent from the parsed syllabus, or known parser gaps. They are
now returned as PYQ-only subjects inside the eligible branch/year/pattern so
their papers remain usable, but they are not force-matched to a core subject
or assigned a guessed semester.

Matched rows and PYQ-only rows sum exactly to the in-catalog total. Their
unique-paper sets can overlap by a handful of hashes when the same PDF appears
in two source folders, so the separate unique columns are not expected to sum
to the in-catalog unique total.

The larger outside-catalog total includes Honors, MBA, ME-level and older
2012/2015/2017 pattern PYQs, plus AIDs 2019-pattern source folders while the
available AIDs syllabus files are 2020/2021/2022. These groups are intentionally
not added as catalog options because the catalog remains syllabus-driven. They
are reported here instead of being silently discarded.

This means all 8,158 PDFs are stored and accounted for. Within eligible
branch/year/pattern groups, in-group PYQ-only subjects are selectable and
clearly marked; source-only groups still need syllabus data before they can
create catalog options. No papers are hidden inside another subject's count.

### All-branch verification

Verified against the live database on 2026-12-03:

- Source-to-database exact set equality: 8,158 PYQ PDFs = 8,158
  `pyq_documents` rows; 28 syllabus PDFs = 28 `syllabus_documents` rows; zero
  missing in either direction.
- `/api/catalog/reconciliation` returns: 8,158 source PDFs, 7,966 unique,
  192 duplicate copies, 28 catalog groups, 2,649 in-catalog rows / 2,600
  unique, 1,932 matched rows / 1,890 unique, 717 PYQ-only rows / 716 unique
  from 97 source folder instances, and 5,509 outside rows / 5,459 unique
  across 71 groups.
- Exhaustive all-branch audit: 25 eligible catalog groups, 286 source subject
  folders collapsed to 284 display entries (187 matched subject entries + 97
  PYQ-only entries); zero failures after aggregating multi-folder matches at
  the subject level.
- Expected multi-folder merges, not mismatches:
  - COMP TE `Embedded System & Internet of Things` (3) +
    `Internet of Things & Embedded Systems_Ele-I` (12) ->
    `Elective I- Internet of Things and Embedded Systems` (15).
  - ENTC SE `Data Structures` (10) + `Data Structures & Algorithms` (2) ->
    `Data structures` (12).
- Live API spot checks return the exact source-folder unique counts and
  documents:
  - IT BE 2019 Sem 7 `Information Storage and Retrieval` = 13.
  - CIVIL BE 2019 Sem 7 `Air Pollution and Control - Ele IV` = 13
    (PYQ-only).
  - ROBOTICS SE 2019 Sem 3 `Control System Engineering` = 12 (PYQ-only).
  - ELECTRICAL BE 2019 Sem 7 `PLC & Scada - Ele III` = 13 (PYQ-only).
  - MECH BE 2019 Sem 7 `Product Design & Development - Ele IV` = 13
    (PYQ-only).
- Dropdown eligibility remains syllabus-driven: AIML years `['TE']`;
  ELECTRONICS & COMP years `['SE', 'TE']`; AIDs years `['SE', 'TE', 'BE']`;
  AIML BE and ELECTRONICS & COMP BE patterns are empty.

### Frontend correction

`AcademicDetailsPage.jsx` now clears dependent catalog arrays when a
branch/year/pattern/semester changes, shows `Loading...` while subject counts
load, shows `Unavailable` on catalog API errors, and shows a genuine-zero
message only when the API successfully returned zero papers.

### Verification added

New `backend/tests/test_phase3_reconciliation.py` covers:

- The IT Information Storage and Retrieval `13` count.
- Unique-hash counting with a duplicate copy.
- Including a `requires_ocr` paper in subject availability.
- Repeat ingestion idempotency.
- Alias/typo matching for the audited subject variants.
- Combined-label matching for `Basic Electronics Engineering` and
  `Engineering Chemistry`, and duplicate-token matching for
  `Virtual Reality & Augmented Reality`.
- A 10-PDF PYQ-only elective appearing with `papers: 10`,
  `hasSyllabus: false`, and 10 accessible documents.
- The reconciliation endpoint counts for matched, PYQ-only and outside rows.
- Rejection of unsafe merges such as Basic Electronics vs Basic Electrical,
  Electrical vs Electronic Circuits, Mathematics II vs III and Honors vs
  non-Honors.

Full backend suite: 13 tests pass. Frontend lint completes with warnings only;
the production build succeeds.
