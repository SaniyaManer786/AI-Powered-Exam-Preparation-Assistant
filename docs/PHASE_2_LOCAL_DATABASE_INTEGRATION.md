# Phase 2 — Local Database Integration

## 1. Phase 2 Overview

Phase 2 connects the existing ExamPrep AI Academic Details screen to the
FastAPI backend and the local SQLite database. Before this phase the
academic form existed only in React memory: values were lost on refresh
and were never associated with the signed-in student.

Phase 2 adds persistent, per-user academic profiles while preserving the
Phase 1 authentication system (signup, login, bcrypt hashing, HTTP-only
session cookies, Remember Me, protected routes, logout and session
restoration).

This document follows the phase numbering in
`docs/ExamPrep_AI_Local_Development_Plan.md`, where Phase 2 is "Local
database integration". The root README also contains a differently
numbered six-phase engineering plan; that plan is separate from this
development-phase numbering.

## 2. Objective

-   Persist the student's academic details in SQLite.
-   Associate each profile with the authenticated user.
-   Load saved details when the student returns to the form.
-   Allow the student to create and update details.
-   Prevent one user from reading or modifying another user's profile.
-   Preserve all Phase 1 behaviour, records and UI.
-   Extend the database safely without recreating it.

## 3. Technology Stack

| Layer | Technology actually used |
| --- | --- |
| Frontend | React 19 + Vite 8, JavaScript |
| Routing | react-router-dom 7 |
| HTTP client | Axios (`withCredentials: true`) |
| Styling | Existing hand-written CSS + Tailwind import |
| Backend | Python 3.13, FastAPI |
| Validation | Pydantic v2 |
| Database access | Python `sqlite3` standard library |
| Database | SQLite |
| Authentication | bcrypt hashes + SQLite-backed session cookies (Phase 1) |
| Tests | Python `unittest` + FastAPI `TestClient` (httpx) |

## 4. Database Architecture

-   Single SQLite database file.
-   Access is centralized through `backend/app/database.py`.
-   `get_connection()` returns a connection with `row_factory =
    sqlite3.Row`, foreign keys enabled, commit on success and rollback on
    error.
-   Schema initialization uses idempotent additive DDL.
-   No ORM or migration framework is used; the safe additive migration
    strategy is described in section 9.
-   WAL journal mode is enabled during initialization.
-   The design keeps data access in service modules so a later
    PostgreSQL migration remains possible.

## 5. Existing Phase 1 Database Integration

Phase 1 created and used these tables:

-   `users` — account records with bcrypt password hashes.
-   `sessions` — SHA-256 hashes of session tokens, expiry and revocation.

Phase 2 does not alter either table. Existing rows are untouched. All
Phase 1 endpoints still use the same tables and cookie behaviour.

The database already contained real Phase 1 test accounts before this
phase. The migration added `academic_profiles` without changing the
existing user or session rows.

## 6. SQLite Database Location

Default location:

``` text
database/examprep.db
```

Resolution and override:

-   Default path is built from the project root by `backend/app/config.py`.
-   `EXAMPREP_DB_PATH` can override the path.
-   Relative override paths are resolved against the `backend/` directory.
-   The parent directory is created automatically.
-   The database is created automatically when the backend starts.

## 7. Database Tables and Their Responsibilities

### `users` (Phase 1, unchanged)

| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER | Primary key, autoincrement |
| `name` | TEXT | Not null |
| `email` | TEXT | Not null, unique index `idx_users_email` (NOCASE) |
| `password_hash` | TEXT | Not null, bcrypt hash |
| `created_at` | TEXT | ISO-8601 UTC timestamp |

### `sessions` (Phase 1, unchanged)

| Column | Type | Notes |
| --- | --- | --- |
| `token_hash` | TEXT | Primary key, SHA-256 of session token |
| `user_id` | INTEGER | Not null, FK to `users(id)` |
| `created_at` | TEXT | Not null |
| `expires_at` | TEXT | Not null |
| `revoked_at` | TEXT | Nullable |
| — | — | Index `idx_sessions_user_id` |

### `academic_profiles` (Phase 2, new)

| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER | Primary key, autoincrement |
| `user_id` | INTEGER | Not null, one profile per user |
| `name` | TEXT | Not null, non-empty (CHECK) |
| `branch_id` | TEXT | Not null, non-empty (CHECK) |
| `branch_label` | TEXT | Not null (human-readable branch label) |
| `year` | TEXT | Not null, non-empty (CHECK) |
| `pattern` | TEXT | Not null, non-empty (CHECK) |
| `semester` | TEXT | Not null, non-empty (CHECK) |
| `subject` | TEXT | Not null, non-empty (CHECK) |
| `created_at` | TEXT | Not null, ISO-8601 UTC timestamp |
| `updated_at` | TEXT | Not null, ISO-8601 UTC timestamp |

Indexes and constraints:

-   Unique index `idx_academic_profiles_user_id` on `user_id`.
-   Foreign key `user_id → users(id) ON DELETE CASCADE`.
-   Check constraints reject whitespace-only values for required text
    fields.
-   Deleting a user cascades to delete that user's academic profile.

No reference tables for branches, years, patterns, semesters or subjects
are created in this phase. The frontend catalog currently supplies the
options, and the backend validates presence and length only, so a later
verified data source can change the options without a schema mismatch. No
unused speculative tables were added.

## 8. Relationships and Foreign Keys

``` text
users (1) ──── (0..1) academic_profiles
   │
   └────── (0..n) sessions
```

-   `academic_profiles.user_id` references `users.id`.
-   `sessions.user_id` references `users.id`.
-   Both are `ON DELETE CASCADE`.
-   Foreign key enforcement is enabled per connection with
    `PRAGMA foreign_keys = ON`.
-   The unique index on `academic_profiles.user_id` enforces at most one
    profile per student and prevents duplicate rows.

## 9. Database Migration Strategy

No migration framework was introduced. The strategy is a safe,
idempotent, additive migration executed from
`backend/app/database.py::initialize_database()`:

1.  Open the existing database (never delete or recreate the file).
2.  Enable foreign keys and WAL.
3.  Run `CREATE TABLE IF NOT EXISTS users` (Phase 1, unchanged).
4.  Run `CREATE TABLE IF NOT EXISTS sessions` (Phase 1, unchanged).
5.  Run `CREATE TABLE IF NOT EXISTS academic_profiles`.
6.  Run `CREATE UNIQUE INDEX IF NOT EXISTS idx_academic_profiles_user_id`.
7.  Commit.

The migration runs automatically when the backend starts because
`backend/main.py` calls `initialize_database()` at import time. It can
also be run manually:

``` powershell
cd backend
python -m app.database
```

Expected output:

``` text
Database schema is up to date.
```

This approach only adds the new table and index. It does not drop tables,
alter Phase 1 columns, or rewrite existing rows. The migration was
applied to the existing development database during Phase 2: user and
session row counts were unchanged.

## 10. Academic Details Module

Backend module: `backend/app/academic/`.

-   `schemas.py` — Pydantic request and response models.
-   `service.py` — SQLite reads/writes, timestamps, error mapping.
-   `routes.py` — authenticated FastAPI endpoints.

Authentication helper: `backend/app/auth/dependencies.py` provides
`get_current_user()`, which reads the Phase 1 session cookie, validates
the session with the existing `get_session_user()` service, and returns
the authenticated user. It raises `401` when no valid session exists.

Behaviour implemented:

-   Full Name is a free text field entered manually by the student.
-   The frontend does not auto-populate the name from the account email
    or login name.
-   Values already in the form are preserved during in-app back/forward
    navigation because they live in the shared React context.
-   On login and on page reload, the saved profile is fetched and shown.
-   Updating a saved profile is supported.
-   A missing profile is treated as a normal "not saved yet" state, not
    an error.
-   The frontend chooses POST or PUT based on whether a profile was
    loaded, and safely retries with the other method if the state is
    stale (`404` on update or `409` on create).

## 11. API Endpoints and Their Request/Response Behaviour

All academic endpoints require the Phase 1 session cookie and derive the
user from the server-side session. A client-supplied user ID is never
trusted.

### `GET /api/academic/profile`

-   Success: `200` with the profile.
-   No profile: `404` with
    `{"detail": "No academic profile has been saved yet."}`.
-   Not authenticated: `401` with
    `{"detail": "Authentication required."}`.

Example response:

``` json
{
  "id": 1,
  "name": "Aarav Sharma",
  "branchId": "COMP",
  "branchLabel": "COMP - Computer Engineering",
  "year": "TE",
  "pattern": "2019 Pattern",
  "semester": "Semester 5",
  "subject": "Database Management Systems",
  "createdAt": "2026-12-01T10:30:00+00:00",
  "updatedAt": "2026-12-01T10:30:00+00:00"
}
```

### `POST /api/academic/profile`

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

-   Success: `201` with the created profile.
-   Profile already exists: `409` with
    `{"detail": "An academic profile already exists. Update it instead."}`.
-   Invalid body: `422` with Pydantic validation details.
-   Not authenticated: `401`.

### `PUT /api/academic/profile`

-   Accepts the same body as `POST`.
-   Success: `200` with the updated profile.
-   No profile exists: `404` with
    `{"detail": "No academic profile has been saved yet."}`.
-   Invalid body: `422`.
-   Not authenticated: `401`.

### Validation rules

-   `name`: required, trimmed, 1–100 characters.
-   `branchId`: required, trimmed, 1–100 characters.
-   `branchLabel`: optional, trimmed, up to 150 characters; falls back to
    `branchId` when empty.
-   `year`: required, 1–20 characters.
-   `pattern`: required, 1–50 characters.
-   `semester`: required, 1–30 characters.
-   `subject`: required, 1–200 characters.
-   Whitespace-only values are rejected.

## 12. Frontend-Backend Integration

Files involved:

-   `frontend/src/app/academicApi.js` — GET, POST, PUT and the
    save-with-retry helper.
-   `frontend/src/context/ExamPrepContext.jsx` — loads the profile after
    authentication, stores it in the existing `academic` state, exposes
    readiness/error flags, and clears profile state on logout.
-   `frontend/src/pages/AcademicDetailsPage.jsx` — submits the existing
    form to the backend, shows loading and success/error notices, blocks
    duplicate submissions, and still navigates to `/pyq-analysis` on
    success.
-   `frontend/src/styles/global.css` — one small additive rule
    (`.academic-page .academic-notice`) for spacing the new notices.

Integration behaviour:

1.  Session restore (`GET /api/auth/me`) succeeds, then
    `GET /api/academic/profile` loads saved values before the protected
    page becomes active.
2.  Login also triggers profile loading.
3.  A `404` is treated as "no saved profile yet" and shows an empty form.
4.  On submit, the page validates the same required fields, sends the
    payload, shows `Saving...` with a spinner, and disables the submit
    button.
5.  On success it shows a success notice briefly, then navigates to
    `/pyq-analysis`.
6.  On error it shows the backend message (or a network message) without
    navigating.
7.  Values remain in shared state when navigating backward and forward.

UI preservation:

-   No layout, field order, theme, typography, icon or navigation
    changes were made.
-   The existing form components (`TextField`, `SelectField`, `Button`,
    `BackButton`) are reused.
-   Existing notice classes (`notice-text`, `notice-error`,
    `notice-success`, `notice-info`) and the existing `spinner` class are
    reused.
-   The existing `branchId`, year, pattern, semester and subject option
    loaders are unchanged.

## 13. Authentication and Authorization

-   Academic endpoints depend on `get_current_user()`, which reuses the
    Phase 1 cookie and `get_session_user()` logic.
-   The user ID is taken from the server-side session, never from the
    request body or query string.
-   Every service query filters or writes by the authenticated
    `user_id`.
-   The unique constraint on `user_id` means a user cannot accidentally
    accumulate multiple profiles.
-   Unauthenticated, expired, revoked or missing sessions receive `401`.
-   A user with a valid session can only read and update that user's own
    profile; tests confirm another user's profile is not exposed or
    modified.
-   Logout revokes the session, clears the cookie and makes academic
    endpoints return `401`.

## 14. Data Validation and Security

-   Backend validation uses Pydantic field constraints plus SQLite
    `CHECK` constraints for required text.
-   Database writes use parameterized SQL (`?` placeholders); no string
    interpolation of user input.
-   `get_connection()` commits on success and rolls back on exceptions.
-   `sqlite3.IntegrityError` on create is mapped to `409`.
-   Other `sqlite3.Error` cases are logged and mapped to a generic `500`
    message.
-   Logs do not include passwords, session tokens or profile field
    values. The duplicate-profile warning logs only the user ID.
-   Passwords remain bcrypt-hashed as in Phase 1; Phase 2 does not touch
    them.
-   Session tokens remain HTTP-only, `SameSite=Lax` cookies; only token
    hashes are stored.
-   This remains local-development security, not production-ready
    security (see limitations).

## 15. Files Created

-   `backend/app/auth/dependencies.py`
-   `backend/app/academic/__init__.py`
-   `backend/app/academic/schemas.py`
-   `backend/app/academic/service.py`
-   `backend/app/academic/routes.py`
-   `backend/tests/test_phase2.py`
-   `backend/requirements-dev.txt`
-   `frontend/src/app/academicApi.js`
-   `docs/PHASE_2_LOCAL_DATABASE_INTEGRATION.md`

## 16. Files Modified

-   `backend/app/database.py` — added the `academic_profiles` table and
    unique index; connection closing during initialization; manual
    migration entry point.
-   `backend/main.py` — registered the academic router; updated API
    title/version.
-   `frontend/src/context/ExamPrepContext.jsx` — profile hydration,
    save-state flags, load-error handling, profile reset on logout, and
    `branchLabel` in the academic state.
-   `frontend/src/pages/AcademicDetailsPage.jsx` — saved-profile
    integration, async submit, saving state, notices, duplicate-submit
    guard.
-   `frontend/src/styles/global.css` — one additive notice spacing rule.
-   `README.md` — Phase 2 documentation, schema, APIs, migration,
    commands, testing and status.

No original syllabus or question-paper PDFs were read, moved or
modified. No Phase 1 file was deleted or replaced.

## 17. Testing Performed and Actual Results

### Backend automated tests

Command:

``` powershell
cd backend
python -m unittest discover -s tests -p "test_*.py" -v
```

Actual result:

``` text
Ran 6 tests in 3.700s
OK
```

The suite passed with `-W error::ResourceWarning` as well, after closing
SQLite connections and test clients explicitly.

Covered:

1.  Migration on a legacy database preserves existing users and adds the
    new table, columns and unique index.
2.  Existing user records are not modified by migration.
3.  Profile creation returns `201`.
4.  Profile fetch returns saved values.
5.  Profile update returns `200` and persists changes.
6.  Duplicate profiles are prevented (`409`, one row).
7.  Invalid and whitespace-only data is rejected (`422`).
8.  Unauthenticated GET/POST/PUT return `401`.
9.  Two users have isolated profiles and updates affect only the caller.
10. Phase 1 signup, duplicate signup rejection, bad login, good login,
    `/me`, session restoration and logout still work.
11. Profile access after logout returns `401`.

### Live server integration check

A temporary SQLite database and a real Uvicorn server on
`127.0.0.1:8010` were used; no development data was affected.

Actual result: `13/13` checks passed:

-   health check
-   unauthenticated profile rejected
-   signup
-   login sets cookie
-   missing profile returns `404`
-   create profile
-   duplicate profile returns `409`
-   fetch profile
-   update profile
-   session restoration
-   profile access via restored session
-   logout
-   profile access rejected after logout

### Real development database migration

Applied with `python -m app.database` from `backend/`.

Before and after comparison:

| Item | Before | After |
| --- | --- | --- |
| `users` rows | 4 | 4 |
| `sessions` rows | 6 | 6 |
| `academic_profiles` rows | (table absent) | 0 |
| Tables | `users`, `sessions`, `sqlite_*` | adds `academic_profiles` |

Final `academic_profiles` columns:

``` text
id, user_id, name, branch_id, branch_label, year, pattern, semester,
subject, created_at, updated_at
```

Final index: `idx_academic_profiles_user_id`.

### Frontend checks

Commands:

``` powershell
cd frontend
npm run lint
npm run build
```

Actual results:

-   `npm run lint` — passed with no reported issues.
-   `npm run build` — succeeded: 2761 modules transformed, output written
    to `frontend/dist/`. A non-fatal warning reported a JS chunk larger
    than 500 kB (existing bundle-size characteristic, not a build
    failure).

### Manual browser checks

The following were not executed in an interactive browser during this
phase and remain to be confirmed manually:

1.  Saved values appear after a page refresh.
2.  Manually entered Full Name is saved and not auto-filled.
3.  Back/forward navigation keeps current form values.
4.  Loading, success and error notices appear correctly.
5.  Updating details persists the new values.
6.  Visual consistency with the existing design.

The code paths behind these behaviours are covered by the API tests,
lint and build, but they are not claimed as browser-verified.

## 18. Commands to Run the Application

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

Open `http://127.0.0.1:5173`. Use `127.0.0.1` for both the frontend and
API so the session cookie is sent consistently.

Apply the database migration only (without starting the server):

``` powershell
cd backend
python -m app.database
```

Run backend tests:

``` powershell
cd backend
pip install -r requirements-dev.txt
python -m unittest discover -s tests -p "test_*.py" -v
```

Run frontend checks:

``` powershell
cd frontend
npm run lint
npm run build
```

## 19. Known Limitations

-   This is local-development security. There is no CSRF token; the
    design relies on `SameSite=Lax` and local use only.
-   Academic option lists still come from the frontend catalog
    (`academic-catalog.json` / `branches.js`). The backend validates
    presence and length but does not verify that a branch, year, pattern,
    semester or subject exists in an authoritative dataset. Reference
    tables should be introduced when ingestion provides verified data.
-   No schema-version table or formal migration framework exists. The
    additive `CREATE ... IF NOT EXISTS` strategy is safe for adding
    tables/indexes, but future column changes would need a dedicated
    migration.
-   `PUT` requires an existing profile and `POST` rejects an existing
    one; the frontend handles `404`/`409` with a single retry. A direct
    API client must choose the correct method.
-   No automated frontend test framework or browser test suite exists.
    The listed browser checks are manual.
-   SQLite remains a single-writer local database; WAL is enabled but no
    connection pooling is used.
-   Existing frontend demo/mock pages for later workflow steps remain
    unchanged and still use mock data.
-   The `backend/.venv` in this workspace did not contain the project
    dependencies during testing; system Python was used. Follow the
    documented install commands for a clean environment.

## 20. Phase 3 Handoff

Phase 3 (syllabus and PYQ ingestion) is now implemented and documented
in
[`PHASE_3_SYLLABUS_PYQ_INGESTION.md`](PHASE_3_SYLLABUS_PYQ_INGESTION.md).

It added the ingestion and syllabus-driven catalog layer while preserving
the Phase 1/2 schema and profile APIs. Question extraction, PYQ
similarity, frequency/priority analysis, recommendation, RAG, Ollama/LLM,
answer generation and PDF generation remain future work.

No source PDFs were modified, and the RAG Knowledge Base remains
undefined and out of scope for Phases 1–3.
