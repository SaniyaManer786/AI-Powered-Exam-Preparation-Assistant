# ExamPrep AI --- Final Local Development Plan

## 1. Project Development Decision

The ExamPrep AI application will first be developed and tested
**completely on the local machine**.

-   No cloud hosting or online deployment is required during initial
    development.
-   No paid APIs or paid infrastructure should be introduced.
-   The application should work locally end to end before online
    deployment is considered.
-   Online deployment and cloud architecture will be evaluated in a
    later phase.
-   Preserve the existing approved UI and design. Do not redesign it
    while implementing backend functionality.

This document records the decisions finalized so far. Treat it as the
current project-level development plan.

## 2. Final Local Development Architecture

  -----------------------------------------------------------------------
  Layer / Component       Selected technology     Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                Existing React or       UI and user
                          Next.js app + Tailwind  interactions
                          CSS                     

  Backend                 Python + FastAPI        APIs and application
                                                  logic

  Database                SQLite                  Users, academic
                                                  details, questions,
                                                  answers and history

  Local file storage      Local folders           Original syllabus/PYQ
                                                  PDFs and generated PDFs

  Vector index            FAISS                   RAG embeddings and
                                                  similarity search

  Local LLM runtime       Ollama                  Running an open-source
                                                  language model locally
  -----------------------------------------------------------------------

**Frontend framework is not yet confirmed.** OpenCode must inspect the
existing repository and identify whether it uses React + Vite, Next.js
or another setup. Keep the current framework. Do not create a second
frontend or migrate frameworks without explicit approval.

## 3. Proposed Project Folder Structure

``` text
ExamPrep-AI/
│
├── frontend/
│
├── backend/
│   ├── app/
│   │   ├── auth/
│   │   ├── academic/
│   │   ├── pyq_analysis/
│   │   ├── question_generation/
│   │   ├── rag/
│   │   ├── answer_generation/
│   │   └── pdf_generation/
│   └── main.py
│
├── data/
│   ├── syllabus/
│   ├── question_papers/
│   ├── processed/
│   ├── rag_knowledge_base/
│   ├── vector_store/
│   └── generated_pdfs/
│
├── database/
│   └── examprep.db
│
├── docs/
│
└── README.md
```

This is the target organization, not an instruction to blindly recreate
or replace the repository. Inspect existing files first.

### Existing source-data folders

The project owner already has `Syllabus/` and
`University Question Papers/` folders. Their contents must be preserved.
The intended organization is to make them available under
`data/syllabus/` and `data/question_papers/`.

Before moving anything, inspect actual paths and contents. Prefer safe
copying or configurable source paths during initial setup. **Never
delete, overwrite, rename or modify original PDFs without explicit
approval.**

The PYQ hierarchy contains branch, academic year (SE/TE/BE), pattern,
subject and PDF files. Preserve this metadata during ingestion.

The syllabus and PYQ collections are source datasets. The RAG Knowledge
Base is a **separate collection** and must not be assumed to be the same
as the syllabus or PYQ folders.

## 4. Local Data Storage Responsibilities

  Data                                        Storage location
  ------------------------------------------- ------------------------------
  Login/signup account records                SQLite
  Student academic details                    SQLite
  Extracted PYQ questions                     SQLite
  Question frequency and priority             SQLite
  RAG source documents                        `data/rag_knowledge_base/`
  Embeddings and vector index                 `data/vector_store/` (FAISS)
  Generated answers and answer history        SQLite
  Generated PDF files                         `data/generated_pdfs/`
  Original syllabus PDFs                      `data/syllabus/`
  Original university question-paper PDFs     `data/question_papers/`
  Intermediate extraction/processing output   `data/processed/`

### Authentication and security

-   Never store plaintext passwords.
-   Use an established password-hashing method with salts.
-   Validate inputs on the backend, not only in the frontend.
-   Keep secrets and local configuration out of source control.
-   Do not describe demo/local authentication as production-ready
    security.
-   Associate each user's data with the correct authenticated user.

### SQLite guidance

SQLite is selected for local development because it is simple and does
not require a separate database server. Design the data-access layer so
a future migration to PostgreSQL is possible. Do not introduce
PostgreSQL during this phase.

## 5. Development Phases and Current Status

    Phase Work                                Status
  ------- ----------------------------------- ---------------
        1 Existing UI and authentication      Implemented
        2 Local database integration          Implemented
        3 Syllabus and PYQ ingestion          Implemented
        4 PYQ analysis engine                 Implemented (Section A)
        5 Question selection workflow         Pending
        6 Separate RAG Knowledge Base         Pending
        7 Local LLM integration with Ollama   Pending
        8 Answer generation                   Pending
        9 PDF generation                      Pending
       10 Complete application testing        Pending

Implement these phases incrementally. Do not implement the entire
backend, RAG pipeline, PYQ engine and PDF workflow in one change.

## 6. Intended Student Workflow

1.  Login / Sign Up.
2.  Enter academic details.
3.  Select branch, year, pattern, semester and subject.
4.  Run PYQ analysis.
5.  Display PYQ-based questions with frequency and priority.
6.  Display syllabus-based practice questions not found in the available
    PYQs. Do not label these as guaranteed or predicted exam questions.
7.  Allow the student to review and select questions.
8.  Generate answers using the separate RAG Knowledge Base and local
    LLM.
9.  Preview generated answers.
10. Generate and download the final PDF.

Keep the existing approved UI, navigation, back buttons, scrolling
behaviour and workflow step indicator functional while connecting
screens to local APIs.

## 7. PYQ and Source-Data Handling Rules

-   Preserve all original PDFs.
-   Support all branches available in the supplied source folders; do
    not restrict the system to AI & DS only.
-   Preserve source metadata such as branch, year, pattern, subject,
    paper name and file path.
-   Extract and store questions in structured form.
-   Avoid reprocessing the same PDFs on every student request. Identify
    already-processed files during ingestion.
-   Keep raw files, extracted/processed data and RAG documents logically
    separate.
-   Report unreadable or failed PDFs instead of silently ignoring them.
-   Discover branch, year, pattern and subject information from the
    supplied folder structure where practical; do not hardcode a limited
    list without checking the data.

Detailed PYQ similarity, clustering and frequency-calculation rules will
be specified in the dedicated PYQ-analysis phase. Do not invent or
silently change analysis rules.

## 8. RAG and Local LLM Rules

-   The RAG Knowledge Base is separate from syllabus and PYQ datasets.
-   Store its source documents under `data/rag_knowledge_base/`.
-   Use FAISS for the local vector index.
-   Use Ollama to run the selected open-source LLM locally.
-   Do not call paid OpenAI, Gemini or other paid LLM APIs.
-   Ollama runs on the local machine; it is not a cloud service.
-   Keep model name and configuration configurable.
-   Generated answers should use retrieved context and must not
    fabricate unsupported facts.
-   If the model is not installed or running, show a clear error instead
    of pretending generation succeeded.

The embedding model, LLM model and RAG document collection have not yet
been finalized. Decide them during the relevant phase based on available
source material and the machine's hardware.

## 9. Local PDF Generation

-   Generate PDFs locally.
-   Save them under `data/generated_pdfs/`.
-   Use clear filenames and avoid unexpectedly overwriting an existing
    document.
-   Ensure PDFs contain selected questions and generated answers in a
    readable format.
-   Provide a working download action in the frontend.
-   Do not upload generated PDFs to cloud storage during local
    development.

## 10. Instructions for OpenCode

### Before making changes

1.  Inspect the complete existing repository structure.
2.  Read the root `README.md` and relevant documentation in `docs/`.
3.  Inspect the frontend framework, package manager, routes, components,
    authentication implementation and current application state.
4.  Inspect the existing `Syllabus/` and `University Question Papers/`
    locations without modifying their contents.
5.  Identify what is already implemented and what is pending.
6.  Present a concise plan for the requested phase before making broad
    changes.

### While implementing

-   Preserve the approved UI design and existing working functionality.
-   Reuse existing components and conventions.
-   Do not replace or migrate the frontend framework.
-   Do not delete or overwrite existing files, data or user work without
    approval.
-   Do not add Firebase, Supabase, cloud storage, paid APIs, paid
    hosting or cloud dependencies during local development.
-   Do not introduce PostgreSQL; use SQLite.
-   Do not mix the RAG Knowledge Base with syllabus/PYQ source folders.
-   Do not implement future phases prematurely.
-   Use environment variables or local configuration for paths and
    settings.
-   Add suitable error handling, validation and logging.
-   Keep code modular and maintainable.
-   Update the root `README.md` when setup, commands, architecture or
    implemented functionality changes.
-   Do not claim a feature is complete unless it has been implemented
    and tested.

### After each phase

1.  Summarize files created or changed.
2.  Explain how to run the application locally.
3.  List tests performed and their results.
4.  Mention unresolved issues or required manual setup.
5.  Clearly distinguish completed work from pending work.

## 11. Current Immediate Priority

**Phase 4 is complete for Section A. Await approval before Phase 5.**

Phase 5 is the question selection workflow. Do not start Section B,
RAG, Ollama integration, answer generation or PDF generation until their
respective phases are explicitly approved.

## 12. Future Online Deployment

Online deployment is intentionally out of scope for the current phase.

After the complete application works reliably on the local machine,
evaluate a suitable deployment architecture. A future migration from
SQLite to PostgreSQL and from local file storage to cloud/object storage
may be considered then.

**Current guiding principle: Build and verify the complete application
locally first. Keep current development free of paid services and cloud
dependencies.**
