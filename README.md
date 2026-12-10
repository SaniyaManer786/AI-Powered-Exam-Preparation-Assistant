# ExamPrep AI

## AI-Powered Exam Preparation Assistant for SPPU Engineering Students

> **Project status:** Phase 1 (local UI and authentication), Phase 2
> (local SQLite database integration for academic details), Phase 3
> (syllabus and PYQ ingestion with a syllabus-driven catalog) and Phase 4
> (Section A PYQ extraction, grouping, frequency and priority analysis)
> implemented and verified; Section B, answer generation and PDF phases
> are pending\
> **Development approach:** OpenCode-assisted, local-first development\
> **Initial deployment target:** Local machine only. Cloud deployment
> will be considered later.
>
> Phase 2 implementation details:
> [`docs/PHASE_2_LOCAL_DATABASE_INTEGRATION.md`](docs/PHASE_2_LOCAL_DATABASE_INTEGRATION.md)\
> Phase 3 implementation details:
> [`docs/PHASE_3_SYLLABUS_PYQ_INGESTION.md`](docs/PHASE_3_SYLLABUS_PYQ_INGESTION.md)\
> Phase 4 implementation details:
> [`docs/PHASE_4_PYQ_ANALYSIS_ENGINE.md`](docs/PHASE_4_PYQ_ANALYSIS_ENGINE.md)

------------------------------------------------------------------------

## 1. Project Overview

**ExamPrep AI** is an AI-powered exam preparation assistant designed for
Savitribai Phule Pune University (SPPU) engineering students.

The system helps students prepare for university examinations by
analysing Previous Year Question Papers (PYQs), identifying frequently
repeated questions and concepts, comparing available PYQs with the
relevant syllabus, and generating mark-oriented answers using a separate
Retrieval-Augmented Generation (RAG) Knowledge Base.

### Main objectives

-   Organize SPPU syllabus documents and previous-year question papers
    branch-wise and subject-wise.
-   Analyse PYQs to identify repeated questions and concepts.
-   Calculate frequency and assign priority levels using data-driven
    logic.
-   Identify syllabus topics/concepts that are not represented in the
    available PYQs.
-   Present two question groups:
    -   **Section A -- PYQ-Based Questions:** Questions and concepts
        identified from previous papers.
    -   **Section B -- Syllabus-Based Practice Questions:** Practice
        questions created for syllabus topics not found in the available
        PYQs. These must not be described as guaranteed exam
        predictions.
-   Allow students to review and select questions.
-   Generate answers using a separate RAG Knowledge Base and an LLM.
-   Generate a formatted academic PDF that students can review and
    download.

### Important project distinction

The **SPPU Academic Data Repository** and the **RAG Knowledge Base** are
separate components.

-   Syllabus and PYQ documents are used for academic organization, PYQ
    analysis, frequency calculation and syllabus coverage analysis.
-   A separate RAG Knowledge Base will supply information for answer
    generation.
-   The sources for the RAG Knowledge Base are currently being
    researched and have **not yet been finalized**.
-   Do not automatically use PYQs or syllabus PDFs as the RAG
    answer-generation knowledge source unless this is explicitly decided
    later.

------------------------------------------------------------------------

## 2. Target Users and Branch Coverage

The application is intended for SPPU engineering students.

The initial scope includes all branches present in the supplied folder
structure:

1.  FE -- First Year Engineering
2.  AIDs -- Artificial Intelligence and Data Science
3.  AIML -- Artificial Intelligence and Machine Learning
4.  CIVIL -- Civil Engineering
5.  COMP -- Computer Engineering
6.  ENTC -- Electronics and Telecommunication
7.  ELECTRICAL -- Electrical Engineering
8.  ELECTRONICS & COMP -- Electronics and Computer Engineering
9.  IT -- Information Technology
10. MECH -- Mechanical Engineering
11. ROBOTICS -- Robotics Engineering

Academic levels such as FE, SE, TE and BE should be supported where
applicable to the branch and where data is available.

The system must be configurable so that new branches, academic years,
semesters, patterns and subjects can be added without redesigning the
application.

### Academic selection fields

The student details screen should collect:

-   Name
-   Academic Year (FE / SE / TE / BE, as applicable)
-   Branch
-   Pattern
-   Semester
-   Subject

Subject options must depend on the selected branch, academic year,
pattern and semester. Do not hardcode a single branch or subject.

------------------------------------------------------------------------

## 3. Technology Stack

The following is the proposed baseline stack for implementation. Items
explicitly marked **TBD** must remain configurable until a final
decision is made.

  -----------------------------------------------------------------------
  Layer                   Technology              Responsibility
  ----------------------- ----------------------- -----------------------
  Frontend                React.js + Vite         Web application UI

  Styling                 Tailwind CSS + Custom   Layout and visual
                          CSS                     styling

  Icons                   Lucide React            Consistent interface
                                                  icons

  Animations              Framer Motion           UI transitions and
                                                  loading animations

  API state               TanStack Query + Axios  API communication and
                                                  request state

  Backend                 Python + FastAPI        REST APIs and
                                                  application logic

  Validation              Pydantic                Request/response
                                                  validation

   ORM                     sqlite3 initially;      Database access
                           SQLAlchemy later

   Database                SQLite locally now;     Structured application
                           PostgreSQL later        data

   Authentication          bcrypt password hashes  Local user accounts and
                           + SQLite-backed HTTP-   protected APIs
                           only session cookies

  Background jobs         Celery                  Long-running processing
                                                  tasks

  Job broker/cache        Redis                   Background job
                                                  coordination and
                                                  caching

  PDF extraction          PyMuPDF                 Text extraction from
                                                  PDFs

  OCR                     Tesseract OCR           Text extraction from
                                                  scanned PDFs

  Data processing         Python + Pandas         Data cleaning and
                                                  analysis

  Embeddings              Sentence Transformers   Semantic vector
                                                  representations

  Initial embedding model all-MiniLM-L6-v2        Initial semantic
                                                  embedding baseline

  Similarity analysis     Scikit-learn / cosine   Similarity and
                          similarity              clustering

  RAG orchestration       LangChain               Retrieval and
                                                  generation pipeline

  Vector database         FAISS or ChromaDB --    Semantic retrieval for
                          TBD                     RAG

  LLM                     Hosted LLM API or other Answer generation
                          selected model -- TBD   

  PDF generation          ReportLab               Final academic PDF
                                                  creation

  Version control         Git + GitHub            Source control

  AI coding assistant     OpenCode                AI-assisted
                                                  implementation
  -----------------------------------------------------------------------

### Stack implementation notes

-   Keep the backend and AI processing in Python.
-   Phase 1 authentication uses SQLite and the Python `sqlite3`
    module. SQLAlchemy/PostgreSQL remain possible later choices.
-   Keep the frontend as a separate React application.
-   Use REST APIs between frontend and backend.
-   Keep LLM provider configuration outside source code and in
    environment variables.
-   Do not commit API keys, passwords or secrets.
-   Do not finalize the LLM provider, vector database or RAG source
    documents until the project owner confirms them.

------------------------------------------------------------------------

## 4. System Architecture

Use a **modular monolith with a background-processing pipeline** for the
initial version. Keep modules separated by responsibility, but do not
introduce microservices at this stage.

### High-level architecture

``` text
                         STUDENT
                            |
                            v
                  React + Vite Frontend
                            |
                       REST APIs
                            |
                            v
                    Python FastAPI
                            |
        +-------------------+-------------------+
        |                   |                   |
        v                   v                   v
  Authentication      Academic Module      Answer Module
        |                   |                   |
        |          +--------+--------+          |
        |          |                 |          |
        |          v                 v          v
        |     PYQ Analysis     Syllabus Analysis RAG Pipeline
        |          |                 |          |
        |          +--------+--------+          v
        |                   |             Separate RAG
        |                   v             Knowledge Base
        |          Question Recommendation       |
        |                   |                    v
        |                   v                   LLM
        |          Section A / Section B          |
        |                   |                    v
        |                   +------------> Generated Answers
        |                                        |
        |                                        v
        +----------------------------------- PDF Generation
                                                 |
                                                 v
                                         Local PDF Storage
```

### Main application modules

1.  **Authentication Module**
    -   Signup and login.
    -   Protected student routes.
    -   User profile and academic details.
2.  **Academic Data Management Module**
    -   Branches, academic years, patterns, semesters and subjects.
    -   Syllabus and PYQ document metadata.
    -   Original document references.
3.  **Document Ingestion Module**
    -   Read uploaded or imported PDF files.
    -   Extract text and use OCR when required.
    -   Parse and store extracted questions.
    -   Preserve source PDF references.
    -   Support validation and correction of extracted data.
4.  **PYQ Analysis Module**
    -   Normalize extracted questions.
    -   Identify semantically similar questions/concepts.
    -   Group related questions.
    -   Calculate frequency across distinct question papers.
    -   Assign configurable priority levels.
5.  **Syllabus Analysis Module**
    -   Parse syllabus units, topics and concepts.
    -   Map PYQ questions/concepts to syllabus topics.
    -   Identify syllabus topics not represented in the available PYQs.
6.  **Question Recommendation Module**
    -   Section A: PYQ-based questions.
    -   Section B: syllabus-based practice questions.
    -   Display marks, frequency, priority and source/year information
        where available.
    -   Allow student selection before answer generation.
7.  **Separate RAG + LLM Module**
    -   Retrieve relevant information from the separately maintained RAG
        Knowledge Base.
    -   Generate answers grounded in retrieved content.
    -   Adjust answer depth according to marks.
    -   The RAG data sources and final LLM/vector database choices
        remain TBD.
8.  **PDF Generation Module**
    -   Compile selected questions and generated answers.
    -   Generate a readable, formatted academic PDF.
    -   Save the PDF locally and provide it for download.

### PYQ frequency and priority logic

Frequency should be calculated using **distinct question papers**, not
the number of duplicate appearances inside one paper.

``` text
Frequency (%) =
(Number of distinct papers containing the question/concept
 / Total number of available papers analysed) * 100
```

Illustrative configurable priority ranges:

  Frequency   Priority
  ----------- -----------
  70--100%    High
  40--69%     Medium
  1--39%      Low
  0%          Not Found

These thresholds are initial suggestions and should be configurable and
validated against the dataset.

Semantic similarity is important because the same concept can be asked
using different wording. Do not rely only on exact string matching.

------------------------------------------------------------------------

## 5. Data Already Provided

The project owner has already organized or collected academic data for
the application.

### 5.1 Syllabus repository

The supplied syllabus folder has a root directory named `SPPU/` and
includes branch folders such as:

``` text
SPPU/
├── FE/
├── AIDs/
├── AIML/
├── CIVIL/
├── COMP/
├── ENTC/
├── ELECTRICAL/
├── ELECTRONICS & COMP/
├── IT/
├── MECH/
└── ROBOTICS/
```

The AIDs folder contains academic-level subfolders such as SE, TE and
BE. Similar branch/year organization should be handled where present in
other folders.

The syllabus processing module should extract, where available:

-   Branch
-   Academic year
-   Pattern
-   Semester
-   Subject name
-   Subject code
-   Units
-   Topics
-   Concepts

Do not assume every branch has identical folder depth or identical
syllabus availability. Inspect the actual files before processing.

### 5.2 University Question Papers repository

The owner has provided a branch-wise, academic-year-wise, pattern-wise
and subject-wise folder structure.

An example path supplied by the owner:

``` text
D:\AI-Powered Exam Preparation Assistant for SPPU Engineering Students\
└── University Question Papers\
    └── Artificial Intelligence and Data Science\
        └── BE\
            └── 2019 Pattern\
                └── Big Data Analytics_Ele.\
                    └── [Question paper PDF files]
```

The hierarchy is:

1.  Branch
2.  Academic year (FE / SE / TE / BE)
3.  Pattern
4.  Subject
5.  Question paper PDFs

Preserve this organization during initial ingestion. Do not rename or
modify original source files without explicit approval.

### 5.3 Data organization rules

For each question paper, store metadata wherever available:

-   Branch
-   Academic year
-   Semester
-   Pattern
-   Subject name
-   Subject code
-   Examination/paper year
-   Original file path
-   Processing status
-   Extracted question records

For syllabus documents, store corresponding branch, year, pattern,
semester and subject metadata.

### 5.4 ZIP / Google Drive source

The owner has discussed downloading an existing Google Drive folder as a
ZIP and extracting it locally. Treat extracted files as source data only
after confirming the owner has permission to download and use them.

-   Preserve original PDFs.
-   Process copies or extracted text.
-   Detect duplicate files using file hashes.
-   Do not assume the local copy automatically syncs when the original
    Drive folder changes.
-   Do not redistribute copyrighted papers or reference documents
    without permission.

### 5.5 RAG Knowledge Base

The RAG Knowledge Base is a separate data source. The owner is currently
researching what material to use.

**Current status: Not provided / not finalized.**

Do not invent, download, scrape, or populate this knowledge base with
arbitrary sources. Build the RAG module so that approved documents can
be added later.

------------------------------------------------------------------------

## 6. Student UI and User Workflow

The current approved visual direction is a clean Navy Blue, Teal and
White academic style based on the selected 10-screen storyboard.

**Frontend requirement: Preserve the approved reference design as
closely as possible.** Do not replace it with a generic admin dashboard
or an unrelated template.

Maintain consistent: - Navy Blue, Teal and White color palette. - Typography
hierarchy. - Rounded cards and borders. - Shadows, gradients and
spacing. - Button styles and icons. - Progress indicators. - Sidebar and
top navigation. - Question list and answer preview layouts.

### Main screens

1.  **Login / Sign In Page**
    -   Email and password.
    -   Login action.
    -   Link to create an account.
    -   Forgot password entry point.
2.  **Sign Up / Create Account Page**
    -   Full name, email, password and confirm password.
    -   Sign-up action.
    -   Link back to login.
3.  **Academic Details Page**
    -   Name, academic year, branch, pattern, semester and subject.
    -   Subject options should depend on the preceding selections.
    -   Submit & Analyse PYQs action.
4.  **PYQ Analysis Processing Page**
    -   Message similar to: "Please Wait, We are Analysing the PYQs..."
    -   Show actual processing stages and progress when available.
    -   Do not show fabricated progress percentages.
5.  **Generated Questions -- Review & Verify**
    -   Section A -- PYQ Based.
    -   Section B -- Syllabus Based.
    -   Display question text, marks, frequency, priority and source
        information where available.
6.  **Select Questions & Generate Answers**
    -   Select/deselect individual questions.
    -   Select all option.
    -   Show selected question count.
    -   Generate Answers action.
7.  **Generating AI Answers (RAG)**
    -   Show retrieval and answer-generation stages.
    -   Show actual progress/status from the backend when available.
8.  **Generated Answers Preview**
    -   Display answers on screen before PDF creation.
    -   Use headings, numbered points and examples where appropriate.
    -   Answer depth should be proportional to marks.
    -   Include diagrams/flowcharts when relevant and supported by the
        retrieved content.
9.  **Create & Download PDF**
    -   Provide a clear Create & Download PDF action.
    -   Generate a formatted document from the selected questions and
        answers.
10. **Downloaded PDF Confirmation**
    -   Confirm successful file creation/download only after the
        operation succeeds.
    -   Offer a way to view the PDF or return to the dashboard.

------------------------------------------------------------------------

## 7. High-Level Workstreams

The following high-level workstreams come from the original project
plan. They are not the same numbering as the implemented milestones
tracked later in this README. Phase 1 authentication, Phase 2
academic-profile persistence and Phase 3 syllabus/PYQ ingestion are
implemented; NLP analysis, recommendation, RAG, answer generation and PDF
generation remain future work.

### Workstream A -- Data Collection & Organization

-   Inspect the existing syllabus and question-paper folders.
-   Understand the actual directory structures and available files.
-   Create a consistent metadata structure for branch, year, pattern,
    semester and subject.
-   Preserve original PDFs.
-   Identify missing or duplicate documents.
-   Prepare the local academic data repository.
-   Do not assume the RAG Knowledge Base is the same as the academic
    repository.

**Expected outcome:** Organized local source data and a clear inventory
of available documents.

### Workstream B -- Data Extraction & Processing

-   Extract text from digital PDFs using PyMuPDF.
-   Use Tesseract OCR for scanned PDFs where necessary.
-   Identify and parse questions, question numbers and marks.
-   Extract syllabus units, topics and concepts.
-   Store structured records in the database.
-   Keep source file references for traceability.
-   Add processing logs and allow extracted data to be
    reviewed/corrected.

**Expected outcome:** Structured syllabus and question-paper data ready
for analysis.

### Workstream C -- NLP-Based PYQ Analysis

-   Normalize question text.
-   Generate semantic embeddings.
-   Calculate semantic similarity.
-   Group questions that assess the same or closely related concepts.
-   Calculate frequency across distinct papers.
-   Assign priority using configurable thresholds.
-   Retain links to original question papers and years.

**Expected outcome:** Reliable question/concept clusters with frequency
and priority information.

### Workstream D -- Question Recommendation

-   Map PYQ questions and concepts to syllabus units/topics.
-   Identify syllabus topics not represented in the available PYQs.
-   Generate Section A -- PYQ-Based Questions.
-   Generate Section B -- Syllabus-Based Practice Questions.
-   Display marks, frequency, priority and source details.
-   Let students review and select questions.

**Expected outcome:** A verified, subject-specific question list for the
student.

### Workstream E -- RAG + LLM Integration

-   Integrate a separate RAG Knowledge Base.
-   Add approved knowledge documents after the owner finalizes the
    sources.
-   Implement document parsing, chunking, embeddings and indexing.
-   Retrieve relevant context for each selected question.
-   Generate answers grounded in retrieved content.
-   Adjust answer depth for 3, 5, 8 or 10 marks as applicable.
-   Include headings, point-wise explanations, examples and relevant
    diagrams.
-   Avoid unsupported claims; indicate when sufficient source material
    is unavailable.

**Expected outcome:** Subject-relevant, mark-oriented answers generated
using the separate RAG Knowledge Base.

### Workstream F -- PDF + Frontend + Deployment

-   Complete the selected React UI screens.
-   Integrate frontend with backend APIs.
-   Generate formatted PDFs using ReportLab.
-   Add answer preview and Create & Download PDF flow.
-   Test the complete student journey.
-   Fix functional, UI and data-processing issues.
-   Keep the initial application running locally.
-   Plan online deployment only after the local version is tested and
    approved.

**Expected outcome:** A working local application from login through
question analysis, answer generation and PDF download.

------------------------------------------------------------------------

## 8. Initial Local-First Development Requirement

**This is an explicit initial requirement. Build and run the project
locally first.**

Initially:

-   Frontend should run on the local development machine.
-   FastAPI backend should run locally.
-   SQLite should be used for local structured data during the current
    phase.
-   PostgreSQL, Redis and Celery are future options and should run
    locally if they are introduced later.
-   Original and processed PDFs should be stored in local project data
    directories.
-   Generated PDFs should be saved to a local output directory before
    download.
-   Use local environment variables and a `.env.example` template.
-   Do not require AWS S3, Vercel, cloud databases or cloud deployment
    for the initial working version.
-   Do not add cloud-dependent services unless the owner explicitly
    approves them.

Suggested local data layout (adapt after inspecting the actual files):

``` text
ExamPrep-AI/
├── frontend/
├── backend/
├── data/
│   ├── raw/
│   │   ├── syllabus/
│   │   └── question_papers/
│   ├── processed/
│   └── generated_pdfs/
├── rag_data/
│   ├── documents/
│   └── indexes/
├── docs/
├── .env.example
├── .gitignore
└── README.md
```

This is a suggested application workspace layout. It does not mean the
owner's existing source folders should be moved or renamed
automatically.

**Important:** "Local storage" here means local development and local
filesystem/database storage. Do not store large PDFs or the entire
academic dataset in browser `localStorage`. Browser storage may be used
only for small client-side preferences where appropriate.

------------------------------------------------------------------------

## 9. Engineering and Implementation Guidelines for OpenCode

OpenCode should act as the AI-assisted coding tool. Follow these rules:

1.  **Understand before coding:** Read this README and inspect the
    existing workspace before creating or modifying files.
2.  **Do not start the entire project in one step:** Work phase by
    phase.
3.  **Plan first:** Before each phase, explain the implementation plan,
    files to be created/changed, dependencies and expected result.
4.  **Preserve existing data:** Never delete, rename, overwrite or
    relocate source PDFs without explicit approval.
5.  **No fabricated data:** Do not invent SPPU subjects, question
    papers, marks, syllabus topics or RAG sources.
6.  **Use configurable metadata:** Do not hardcode only AIDs or one
    subject. Support all listed branches.
7.  **Keep modules maintainable:** Separate frontend, backend,
    ingestion, analysis, recommendation, RAG and PDF responsibilities.
8.  **Validate outputs:** Test extraction, question grouping, frequency
    calculations, API responses and PDF output.
9.  **Be transparent:** Report incomplete features, assumptions, errors
    and missing data.
10. **Protect secrets:** Never expose credentials or commit `.env`
    files.
11. **Match the UI reference:** Do not redesign the selected interface.
    Use its screenshot/storyboard as the visual baseline and compare
    implementation screenshots during development.
12. **Wait for approval:** Do not move to the next development phase
    until the owner reviews and approves the current phase.

### First task for OpenCode

Do not immediately generate the full application.

Start by:

1.  Reading this README completely.
2.  Inspecting the current project workspace and existing data
    directories.
3.  Reporting the detected folder structure and available files.
4.  Identifying missing information and potential data issues.
5.  Proposing the implementation plan for Phase 1.

Wait for the owner's approval before making significant changes.

------------------------------------------------------------------------

## 10. Decisions and Open Items

### Decisions established so far

-   Project: AI-Powered Exam Preparation Assistant for SPPU Engineering
    Students.
-   Initial branch coverage: all 11 branches listed in this README.
-   UI: the approved Navy Blue, Teal and White 10-screen storyboard is
    the visual reference.
-   Initial development: local machine and local storage.
-   Architecture direction: modular monolith with background processing
    where required.
-   PYQ analysis and syllabus gap analysis are separate from the RAG
    answer-generation knowledge source.
-   Development will be assisted by OpenCode.
-   Implementation follows the high-level workstreams in this README and
    the verified phase milestones recorded in the phase status table.

### Items intentionally not finalized

-   Exact RAG Knowledge Base sources and documents.
-   Final LLM provider/model.
-   Final vector database (FAISS or ChromaDB).
-   Final cloud hosting and deployment provider.
-   Any additional production infrastructure.

Do not make these decisions on the owner's behalf. Keep the
implementation configurable until they are finalized.

------------------------------------------------------------------------

## 11. Project Success Criteria

The initial local version should allow a student to:

1.  Sign up or log in.
2.  Enter academic details and select a valid branch, year, pattern,
    semester and subject.
3.  Start PYQ analysis and see meaningful processing status.
4.  View PYQ-based and syllabus-based practice questions.
5.  Review and select questions.
6.  Generate answers using the separate RAG Knowledge Base once
    configured.
7.  Preview generated answers.
8.  Create and download a formatted PDF.

The system should preserve source traceability, avoid fabricated
analysis results, and support all branches for which valid source data
is available.

------------------------------------------------------------------------

## 12. Local Authentication Setup and Verification (Phase 1)

### Implemented behavior

-   Signup creates a local account in SQLite. Passwords are hashed with
    bcrypt and are never stored as plaintext.
-   Login verifies the password and creates a server-side session in
    SQLite. The browser receives an HTTP-only, `SameSite=Lax` cookie
    containing a random session token. Only the SHA-256 hash of that
    token is stored in the database.
-   `Remember me` creates a persistent cookie. Without it, the browser
    receives a session cookie that is removed when the browser session
    ends.
-   Signup navigates to Login after success. Login navigates to Academic
    Details after success.
-   Protected application routes redirect unauthenticated users to
    Login. Login and Signup redirect already authenticated users to the
    application.
-   The session is restored from the HTTP-only cookie on page reload.
-   Logout revokes the server-side session and clears the cookie.
-   The Forgot Password action states that email-based recovery will be
    available after an email service is integrated. No email is sent.
-   This is local-development authentication and is not described as
    production-ready security.

### Local backend setup

From the project root, in PowerShell:

``` powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The SQLite database is created automatically at:

``` text
database/examprep.db
```

### Local frontend setup

In a second terminal, from the project root:

``` powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`. Use `127.0.0.1` consistently for the
frontend and API so the local session cookie is sent correctly.

### Configuration

Backend variables are read from the environment. Defaults work without
a `.env` file. See `backend/.env.example`.

-   `EXAMPREP_DB_PATH`: SQLite database path. Default:
    `../database/examprep.db`.
-   `EXAMPREP_CORS_ORIGINS`: comma-separated allowed frontend origins.
-   `EXAMPREP_COOKIE_NAME`: session cookie name.
-   `EXAMPREP_SESSION_TTL_HOURS`: lifetime without `Remember me`.
-   `EXAMPREP_REMEMBER_TTL_DAYS`: lifetime with `Remember me`.
-   `EXAMPREP_SYLLABUS_DIR`: syllabus PDF root. Default: `Syllabus`.
-   `EXAMPREP_PYQ_DIR`: PYQ PDF root. Default:
    `University Question Papers`.

Frontend variable:

-   `VITE_API_BASE_URL`: API base URL. Default is derived from the current
    browser hostname at port `8000`; `frontend/.env.example` uses
    `http://127.0.0.1:8000`.

### Authentication endpoints

-   `POST /api/auth/signup`: creates a user account.
-   `POST /api/auth/login`: verifies credentials and sets the session
    cookie.
-   `POST /api/auth/logout`: revokes the session and clears the cookie.
-   `GET /api/auth/me`: returns the authenticated user for session
    restoration.
-   `GET /api/health`: local API health check.

### Verification checklist

Run:

``` powershell
cd frontend
npm run lint
npm run build
```

Verify in the browser:

1.  Direct access to a protected page redirects to Login.
2.  Empty and invalid Signup fields show validation messages.
3.  A new account is created and the user is sent to Login.
4.  Reusing the same email shows a duplicate-account error.
5.  Wrong credentials show a clear invalid-login error.
6.  A stopped backend shows a clear connection error.
7.  Correct credentials reach Academic Details.
8.  `Remember me` creates a persistent HTTP-only cookie.
9.  Login without `Remember me` creates a session cookie.
10. Reloading a protected page keeps the authenticated session.
11. Login and Signup redirect authenticated users away.
12. Logout clears the session, removes the cookie and redirects to Login.
13. The Forgot Password action does not claim that an email was sent.

------------------------------------------------------------------------

## 13. Local Database Integration (Phase 2)

Phase 2 connects the existing Academic Details screen to the FastAPI
backend and the local SQLite database. Phase 1 authentication, sessions,
cookies and protected routes are unchanged.

Full implementation notes:
[`docs/PHASE_2_LOCAL_DATABASE_INTEGRATION.md`](docs/PHASE_2_LOCAL_DATABASE_INTEGRATION.md)

### Database location

SQLite continues to be used at:

``` text
database/examprep.db
```

The default path can be overridden with `EXAMPREP_DB_PATH`. The database
is created automatically when the backend starts.

### Database schema overview

Phase 1 tables (unchanged):

-   `users` — `id`, `name`, `email`, `password_hash`, `created_at`.
-   `sessions` — `token_hash`, `user_id`, `created_at`, `expires_at`,
    `revoked_at`.

Phase 2 table (additive):

-   `academic_profiles` — one saved academic profile per user:
    -   `id` INTEGER PRIMARY KEY AUTOINCREMENT
    -   `user_id` INTEGER NOT NULL, unique per user
    -   `name` TEXT NOT NULL
    -   `branch_id` TEXT NOT NULL
    -   `branch_label` TEXT NOT NULL
    -   `year` TEXT NOT NULL
    -   `pattern` TEXT NOT NULL
    -   `semester` TEXT NOT NULL
    -   `subject` TEXT NOT NULL
    -   `created_at` TEXT NOT NULL
    -   `updated_at` TEXT NOT NULL
    -   `FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE`
    -   `UNIQUE INDEX idx_academic_profiles_user_id ON academic_profiles(user_id)`

Branch, year, pattern, semester and subject are stored as text. They are
not restricted to a hardcoded list; the frontend catalog supplies the
options and the backend validates that values are present and bounded in
length.

### Academic Details APIs

All endpoints require the Phase 1 session cookie. The backend derives the
user from the session; no user ID is accepted from the client.

| Method | Endpoint | Behaviour |
| --- | --- | --- |
| GET | `/api/academic/profile` | Returns the signed-in user's saved profile, or `404` when none exists. |
| POST | `/api/academic/profile` | Creates the profile. Returns `201`; returns `409` if one already exists. |
| PUT | `/api/academic/profile` | Updates the existing profile. Returns `200`; returns `404` if none exists. |

Request body:

``` json
{
  "name": "Aarav Sharma",
  "branchId": "COMP",
  "branchLabel": "COMP - Computer Engineering",
  "year": "TE",
  "pattern": "2019 Pattern",
  "semester": "Semester 5",
  "subject": "Database Management Systems"
}
```

Validation is enforced on the backend with Pydantic and SQLite `CHECK`
constraints. Invalid or whitespace-only values are rejected with `422`.

### Safe migration strategy

No database file is recreated or overwritten. `initialize_database()`
runs idempotent additive DDL (`CREATE TABLE IF NOT EXISTS` and
`CREATE UNIQUE INDEX IF NOT EXISTS`) at backend startup, which adds the
new table to an existing Phase 1 database while preserving all existing
rows.

To apply the migration manually without starting the server:

``` powershell
cd backend
python -m app.database
```

### Local setup and run commands

Backend (terminal 1, project root):

``` powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Frontend (terminal 2, project root):

``` powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173` and use `127.0.0.1` consistently for the
frontend and API so the session cookie is sent.

### Testing

Backend tests use `unittest` and FastAPI's `TestClient` against a
temporary database. Install the development dependency first:

``` powershell
pip install -r backend\requirements-dev.txt
cd backend
python -m unittest discover -s tests -p "test_*.py" -v
```

The tests cover migration of an existing database, profile
create/read/update, duplicate prevention, invalid input rejection,
authentication protection, user isolation, and continued Phase 1
signup/login/logout/session restoration.

Frontend checks:

``` powershell
cd frontend
npm run lint
npm run build
```

Manual browser checks for the Academic Details screen:

1.  Sign in and open `/academic-details`.
2.  Saved values load after a page refresh (after saving once).
3.  Enter a Full Name manually; it is not auto-filled from the account.
4.  Submit; the button shows a saving state, then the PYQ screen opens.
5.  Return to `/academic-details`; values are preserved and editable.
6.  Change a value and submit again; the update succeeds.
7.  Stop the backend and submit; an error message is shown.

### Phase status

| Phase | Status |
| --- | --- |
| Phase 1 — UI and local authentication | Implemented and tested |
| Phase 2 — Local SQLite academic profile integration | Implemented and tested (backend tests, lint and build executed; manual browser checks listed above) |
| Phase 3 — Syllabus and PYQ ingestion with syllabus-driven catalog | Implemented and verified against the real local PDF corpus |
| Later phases — PYQ analysis, recommendations, RAG, LLM, answers, PDF, full testing | Planned, not started |

Not implemented in Phases 1–3: question extraction, similarity/clustering,
frequency/priority analysis, syllabus-gap analysis, RAG, Ollama/LLM
integration, answer generation, and PDF generation.

------------------------------------------------------------------------

## 14. Syllabus and PYQ Ingestion (Phase 3)

Phase 3 ingests the existing local `Syllabus/` and
`University Question Papers/` PDFs into SQLite and drives the Academic
Details dropdowns from actual syllabus data. Source PDFs are never
renamed, moved, modified or deleted.

Full implementation notes:
[`docs/PHASE_3_SYLLABUS_PYQ_INGESTION.md`](docs/PHASE_3_SYLLABUS_PYQ_INGESTION.md)

### What was added

-   Additive tables: `syllabus_documents`, `syllabus_document_text`,
    `syllabus_subjects`, `pyq_documents`, `pyq_document_text`.
-   PDF discovery, SHA-256 hashing, idempotent/incremental ingestion, and
    PyMuPDF text extraction.
-   Hybrid syllabus parsing (course-code text first, table fallback when
    needed) with validated subjects only.
-   Authenticated ingestion endpoints and syllabus-driven catalog
    endpoints.
-   Dynamic Branch / Year / Pattern / Semester / Subject dropdowns on the
    Academic Details screen, with separate PYQ paper counts.

### Source configuration

-   `EXAMPREP_SYLLABUS_DIR`: default `<project root>/Syllabus`.
-   `EXAMPREP_PYQ_DIR`: default `<project root>/University Question Papers`.
-   OCR is not installed; scanned PDFs are marked `requires_ocr` rather
    than reported as successfully extracted.

### Actual ingestion results

-   Syllabus: 28 PDFs discovered and ingested, 28 documents and 309
    subject rows, 0 failures. A repeat run skipped all 28 unchanged files.
-   PYQs: 8,158 PDFs discovered and ingested, 0 skipped on the first run.
    They represent 7,966 unique SHA-256 papers plus 192 duplicate copies.
    7,908 `extracted`, 70 `partial`, 179 `requires_ocr`, 1 `failed`
    (a corrupt Honors PDF). A repeat run skipped all 8,158 files in about
    14 seconds.
-   Catalog availability comes only from valid syllabus documents. For
    example, AIML appears for TE only, ELECTRONICS & COMP for SE/TE, and
    FE has its own FE entry. PYQ-only branches/years do not create
    catalog options.
-   Subject counts now use conservative alias/typo matching and
    `COUNT(DISTINCT file_hash)` per subject. Failed and OCR-needed papers
    remain counted as available. The IT / BE / 2019 Pattern / Semester 7 /
    Information Storage and Retrieval example now returns 13.

### Catalog and ingestion APIs

All endpoints require the Phase 1 session cookie.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/ingestion/syllabus?force=false` | Ingest/refresh syllabus PDFs. |
| POST | `/api/ingestion/pyq?force=false` | Ingest/refresh PYQ PDFs. |
| POST | `/api/ingestion/all?force=false` | Run both ingestion jobs. |
| GET | `/api/ingestion/status` | Ingestion/catalog summary. |
| GET | `/api/catalog/branches` | Branches with valid syllabus data. |
| GET | `/api/catalog/years?branchId=` | Years available in syllabus data. |
| GET | `/api/catalog/patterns?branchId=&year=` | Patterns for the selection. |
| GET | `/api/catalog/semesters?branchId=&year=&pattern=` | Semesters for the selection. |
| GET | `/api/catalog/subjects?branchId=&year=&pattern=&semester=` | Subjects with separate PYQ paper counts. |

### Run and verify

``` powershell
# Apply schema or ingest without the server
cd backend
python -m app.database
python -c "from app.ingestion.service import ingest_all; print(ingest_all())"

# Backend tests
cd backend
python -m unittest discover -s tests -p "test_*.py" -v

# Frontend checks
cd frontend
npm run lint
npm run build
```

Current verification: 12 backend tests pass, frontend lint has warnings
only (no errors), and the production build succeeds.

Known Phase 3 limitations: OCR is unavailable, one corrupt PYQ is
recorded as failed, PYQ patterns are missing for some Honors and
ELECTRONICS & COMP papers, and syllabus subject parsing remains
heuristic. All 8,158 PYQ PDFs are stored and reported, but source
subject folders without a matching syllabus subject/semester (mostly
electives, Honors, older patterns, or parser gaps) remain outside the
syllabus-driven subject counts and are reported in the Phase 3
reconciliation section instead of being force-matched.

------------------------------------------------------------------------

**End of README**
