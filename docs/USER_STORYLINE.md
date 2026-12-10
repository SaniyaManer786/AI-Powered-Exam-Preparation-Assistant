# User Storyline — ExamPrep AI

**Project:** AI-Powered Exam Preparation Assistant for SPPU Engineering Students  
**Document purpose:** Explain the complete student journey, user goals, system responses, and expected UI behavior to OpenCode and future developers.  
**Implementation stage:** Frontend UI prototype first, using mock data and local development.

---

## 1. Product Vision

ExamPrep AI is an academic exam-preparation assistant for SPPU engineering students across the supported engineering branches.

A student should be able to select their academic details, review important questions identified from previous-year question papers (PYQs), practise additional syllabus-based questions, generate answers using a separate RAG knowledge base, preview the answers, and create a downloadable PDF for revision.

The intended experience should be simple and guided. The student should not need to understand how document processing, question analysis, retrieval, or answer generation works internally.

---

## 2. Primary User

### Student

The main user is an SPPU engineering student who wants to prepare for a particular subject's examination.

The student may:
- Sign in to an existing account.
- Create an account if they are new.
- Choose their year, branch, pattern, semester, and subject.
- Review questions presented by the application.
- Select the questions they want answers for.
- Read generated answers.
- Download a PDF for offline study.

### Admin / Data Manager

An admin role may be introduced in a later phase to manage syllabus documents, question papers, reference material, and processing. The student-facing storyline below does not depend on an admin interface being implemented now.

---

## 3. Complete Student Journey

The following storyline describes the intended product behavior. During the current frontend phase, backend-dependent operations must be represented using clearly identified mock data and simulated progress only.

### Step 1 — Student opens ExamPrep AI

**Student action**
- Opens the ExamPrep AI web application.

**System response**
- Displays the Login / Sign In page.
- Introduces the product as an AI-powered exam preparation assistant.
- Shows the main benefits: PYQ Analysis, RAG Answers, and Download PDF.

**Expected screen**
- Screen 1: Login / Sign In.

### Step 2 — Student signs in or creates an account

**Student action**
- If the student already has an account, enters email and password and selects Login.
- If the student is new, selects Sign Up and enters their full name, email, and password.

**System response**
- Validates the form fields on the frontend.
- Shows suitable validation messages when required fields are missing or invalid.
- On successful demo submission, continues to Academic Details.

**Expected screens**
- Screen 1: Login / Sign In.
- Screen 2: Sign Up / Create Account.

**Important**
- Account creation and login use a local SQLite-backed backend in the implemented Phase 1 flow. Sessions are local to this machine; no cloud account or email service is used.

### Step 3 — Student enters academic details

**Student action**
- Reviews or enters their name.
- Selects their academic year: FE, SE, TE, or BE, as applicable.
- Selects their engineering branch.
- Selects the applicable pattern.
- Selects the semester.
- Selects the subject.

**System response**
- Displays the selected details clearly.
- Uses the selections to determine which academic question-paper and syllabus data would be relevant.
- Keeps dependent dropdowns consistent. For example, available subjects should depend on the selected branch, year, pattern, and semester.

**Supported branch list**
- FE — First Year Engineering
- AIDs — Artificial Intelligence and Data Science
- AIML — Artificial Intelligence and Machine Learning
- CIVIL — Civil Engineering
- COMP — Computer Engineering
- ELECTRICAL — Electrical Engineering
- ELECTRONICS & COMP — Electronics and Computer Engineering
- ENTC — Electronics and Telecommunication
- IT — Information Technology
- MECH — Mechanical Engineering
- ROBOTICS — Robotics and Automation

Use the actual branch names and folder naming already present in the project wherever possible. Do not silently rename the user's source folders.

**Expected screen**
- Screen 3: Fill Academic Details.

### Step 4 — Student submits details and waits for PYQ analysis

**Student action**
- Selects **Submit & Analyse PYQs**.

**Intended system behavior in the complete product**
- Finds the relevant question papers for the selected academic details.
- Extracts questions and marks from the available papers.
- Identifies similar or repeated questions/concepts.
- Calculates frequency and priority using the number of distinct papers containing a question/concept.
- Maps relevant questions to the subject syllabus.
- Prepares two question groups.

**Student experience**
- Sees a clear progress screen and does not have to remain on the form.
- Can understand the broad stages being performed.

**Expected screen**
- Screen 4: Analysing PYQs (Processing).

**Progress labels shown in the UI**
1. Reading Question Papers
2. Identifying & Grouping Questions
3. Calculating Frequency & Priority
4. Mapping with Syllabus

**Current frontend-phase rule**
- This process is simulated with mock progress only. No PDFs are read and no actual analysis is performed yet.

### Step 5 — Student reviews the generated question groups

**Intended system output**

The application presents two sections:

#### Section A — PYQ-Based Questions
Questions identified from the selected subject's available previous-year papers. Each question may show:
- Question text.
- Marks.
- Frequency across distinct papers.
- Priority or frequency indicator, where available.
- Selection checkbox.

#### Section B — Syllabus-Based Practice Questions
Questions created from syllabus topics that are not adequately represented in the available PYQs.

These are additional practice questions based on syllabus coverage. They must **not** be presented as guaranteed predictions of future examination questions.

**Student action**
- Switches between Section A and Section B.
- Reads the questions.
- Verifies the wording.
- Selects or deselects questions.

**Expected screen**
- Screen 5: Generated Questions (Review & Verify).

**Important**
- During the current frontend phase, show illustrative mock questions only. Clearly identify mock/demo content in the implementation.

### Step 6 — Student confirms question selection

**Student action**
- Reviews the selected questions.
- Removes questions they do not want answered.
- Returns to edit the question list if necessary.
- Selects **Generate Answers with AI** when ready.

**System response**
- Displays an analysis summary:
  - Total Questions
  - PYQ Questions
  - Syllabus Questions
  - Selected Questions
- Displays the selected question list with marks.
- Keeps selection state when navigating between the review and selection screens.

**Expected screen**
- Screen 6: Select Questions & Generate Answers.

### Step 7 — System generates answers using RAG

**Intended system behavior in the complete product**
- Takes each selected question.
- Uses a separate, curated knowledge base as the source for answer information.
- Retrieves relevant study material from that knowledge base.
- Passes the question, marks, and retrieved context to the LLM.
- Generates an answer grounded in the retrieved material.
- Produces an answer appropriate to the marks.

**Knowledge-base clarification**
- The RAG knowledge base is separate from the raw Syllabus and PYQ repositories.
- The owner is currently researching and deciding which study/reference sources will be used for this knowledge base.
- Do not assume that PYQ PDFs or syllabus PDFs are the RAG knowledge base.
- Do not invent knowledge-base sources or begin indexing documents until the owner confirms the source material.

**Answer formatting expectations**
- 3-mark answers: concise and focused.
- 5-mark answers: moderately detailed.
- 8–10-mark answers: more comprehensive, with suitable headings and explanations.
- Prefer clear headings, numbered points, bullet points, examples, and diagrams/flowcharts when relevant.
- Avoid unnecessary filler and keep the answer relevant to the question.

**Student experience**
- Sees progress while answers are being generated.
- Can understand whether retrieval, answer generation, or document compilation is in progress.

**Expected screen**
- Screen 7: Generating AI Answers (RAG).

**Current frontend-phase rule**
- Simulate this progress using mock state. Do not call an LLM, perform retrieval, or claim that real RAG generation occurred.

### Step 8 — Student previews generated answers

**System response**
- Displays the generated answer for each selected question.
- Shows the question and its marks.
- Organizes answers into readable sections.
- Allows the student to expand and collapse individual answers.
- Provides a scrollable reading area.

**Student action**
- Reads and reviews the answers.
- Expands or collapses questions as needed.
- Checks that answer depth is appropriate to the marks.

**Expected screen**
- Screen 8: Answers Generated (Preview).

**Current frontend-phase rule**
- Use clearly labelled illustrative answer content. Do not present mock answers as verified academic answers.

### Step 9 — System confirms document readiness

**System response**
- Shows a success-style document-ready page after the demo answer workflow completes.
- Explains that the selected answers are ready to be compiled.
- Provides two actions:
  - **Create & Download PDF**
  - **View Answers**

**Student action**
- Chooses View Answers to return to the answer preview, or
- Chooses Create & Download PDF to create the document.

**Expected screen**
- Screen 9: Final Document Ready.

**Important**
- Show a completed/success state only after the relevant frontend demo operation has completed. Do not claim a file was downloaded if no file was actually created and downloaded.

### Step 10 — Student downloads the PDF

**Intended PDF content**
- ExamPrep AI heading/logo.
- Title: SPPU Exam Preparation – Model Answers.
- Student's selected academic details:
  - Branch
  - Year
  - Pattern
  - Subject
- Each selected question with marks.
- Corresponding answer with headings and point-wise explanations.
- Relevant diagrams/flowcharts where available.
- Consistent page layout suitable for reading and printing.

**Student action**
- Downloads the generated PDF to their device.
- Opens it later for offline revision.

**Expected output**
- Screen 10: Downloaded PDF Sample / PDF document appearance.

**Current frontend-phase rule**
- The PDF may use mock answer data. A download-success message must only appear if a real file has been generated and the browser download has been initiated successfully.

---

## 4. Journey at a Glance

```text
Open ExamPrep AI
       |
       v
Login / Sign Up
       |
       v
Enter Academic Details
       |
       v
Submit & Analyse PYQs
       |
       v
PYQ Analysis Progress
       |
       v
Review Questions
  |             |
  v             v
Section A     Section B
PYQ-Based     Syllabus-Based
  |             |
  +------v------+
         |
         v
Select Questions
         |
         v
Generate Answers
         |
         v
RAG Answer Generation
         |
         v
Preview Answers
         |
         v
Document Ready
      |       |
      |       +----> View Answers
      v
Create & Download PDF
         |
         v
PDF available on student's device
```

---

## 5. What the Student Should Feel

The experience should feel:

- **Guided:** The student always knows the current step and next action.
- **Clear:** Academic selections, question marks, frequency, and selected counts are easy to understand.
- **Transparent:** Progress indicators explain what the system is doing.
- **In control:** The student reviews and selects questions before answer generation.
- **Useful:** Answers are organized according to marks and are easy to revise.
- **Reliable:** The application must not claim that analysis, RAG generation, or downloading succeeded when it has not.

---

## 6. Rules for the Current Frontend-Only Phase

The product storyline describes the intended complete application. The current implementation phase is deliberately limited to the user interface.

### Build now

- All ten screens.
- Navigation between screens.
- Form validation and dropdown interactions using mock data.
- Mock question lists for both sections.
- Question selection and selected-question counts.
- Simulated analysis and answer-generation progress.
- Mock answer preview with expandable sections.
- A working demo PDF download only if it can be generated reliably in the frontend.
- Responsive behavior for desktop, tablet, and mobile.

### Do not build now

- Real login/signup or authentication backend.
- Reading or extracting the raw syllabus PDFs.
- Reading or extracting the raw PYQ PDFs.
- OCR or document parsing.
- Actual repeated-question detection or frequency calculations.
- Actual syllabus gap analysis.
- RAG retrieval or vector indexing.
- LLM/API integration.
- Backend services or cloud deployment.

### Preserve existing raw data

The project already contains:
- `Syllabus/`
- `University Question Papers/`

These directories are source material for later development. Keep their contents unchanged. The frontend should not scan or process them during this phase.

### Local-first development

- Run the frontend locally during development.
- Keep mock data in frontend source files.
- Use browser storage only for small demo preferences or temporary UI state if required.
- Do not store raw PDFs or a large knowledge base in browser `localStorage`.
- Do not introduce cloud storage or production deployment in this phase.

---

## 7. Future Product Dependencies (Not Yet Finalized)

The following decisions remain open and must not be guessed by the implementation agent:

1. Exact RAG knowledge-base sources and usage permissions.
2. LLM provider/model and integration approach.
3. Final backend and database implementation details.
4. Production hosting and deployment provider.
5. Exact admin ingestion and document-verification workflow.
6. Final PDF generation implementation and diagram-rendering strategy.

OpenCode should keep the frontend modular so these capabilities can be integrated later without redesigning the student journey.

---

## 8. Instructions to OpenCode

Use this document together with:
- `README.md` — project purpose, stack, architecture, data and phases.
- `docs/UI_DESIGN_SPEC.md` — exact visual guidance for the ten screens.
- `docs/ui-reference/page_01.png` to `page_10.png` — visual references, if present.

Before coding:
1. Read all three sources.
2. Inspect the existing workspace without modifying the raw data directories.
3. Explain the student journey in your own words.
4. Map each journey step to its UI screen and route.
5. Identify which interactions are real frontend behavior and which are mock simulations.
6. Propose the implementation sequence.
7. Wait for the project owner's approval.

During implementation:
- Follow the supplied reference designs closely.
- Do not add unrequested product features or redesign the flow.
- Keep mock data separate from UI components.
- Implement and visually verify one screen at a time.
- Ask before making a decision that changes the agreed user journey.

**End of User Storyline.**
