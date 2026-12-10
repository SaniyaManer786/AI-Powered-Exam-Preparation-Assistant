# UI Design Specification — ExamPrep AI

**Document purpose:** Visual and functional specification for implementing the 10-screen frontend reference in OpenCode.  
**Project:** AI-Powered Exam Preparation Assistant for SPPU Engineering Students  
**Status:** Frontend-only implementation with mock data  
**Reference set:** `page_01.png` through `page_10.png` (provided UI screenshots)

---

## 1. Instructions for OpenCode

Read this document before implementing any UI. The ten reference screenshots are the source of truth for the visual design.

### Mandatory rules

1. Reproduce the supplied screenshots as closely as practical. Do not substitute a generic dashboard template or independently redesign the screens.
2. If the reference images are available in `docs/ui-reference/`, inspect each image before implementation:
   - `page_01.png` — Login / Sign In
   - `page_02.png` — Sign Up / Create Account
   - `page_03.png` — Academic Details
   - `page_04.png` — PYQ Analysis Processing
   - `page_05.png` — Generated Questions / Review & Verify
   - `page_06.png` — Select Questions & Generate Answers
   - `page_07.png` — Generating AI Answers (RAG)
   - `page_08.png` — Generated Answers Preview
   - `page_09.png` — Final Document Ready
   - `page_10.png` — Downloaded PDF Sample
3. If OpenCode's active model cannot inspect images, use this specification and ask the project owner for clarification where a visual detail is not sufficiently described. Do not claim pixel-perfect matching without visual comparison.
4. Build only the frontend in this phase. Use mock data and simulated interactions where needed.
5. The original frontend-only phase excluded backend services. Current Phase 1 adds local authentication only; PDF parsing, OCR, PYQ analysis, RAG, LLM calls and cloud deployment remain out of scope.
6. Do not read, move, rename, modify, delete, or process files inside `Syllabus/` or `University Question Papers/`. These are raw data repositories reserved for later phases.
7. Do not invent actual SPPU questions or analysis results. Clearly mark any illustrative content as demo/mock data.
8. Work screen by screen. Run the app, compare screenshots with the reference, fix differences, and wait for approval before proceeding to the next screen.

### Initial task

Inspect the workspace and report:
- Existing files and folders.
- Whether all ten reference images are accessible.
- Current frontend setup, if any.
- Proposed React component and route structure.
- Any missing visual assets (logo, illustration, avatar) and how you propose to handle them.

Do not modify files or begin coding until the project owner approves the plan.

---

## 2. Product UI Overview

The interface is a modern, friendly, academic web application called **ExamPrep AI**.

It helps SPPU engineering students:
- Sign in or create an account.
- Enter academic details.
- View a simulated PYQ analysis progress screen.
- Review PYQ-based and syllabus-based practice questions.
- Select questions for answer generation.
- View a simulated RAG/LLM generation process.
- Preview generated answers.
- Create and download a formatted PDF.

### Visual identity

- **Primary theme:** Purple and white.
- **Mood:** Clean, trustworthy, modern, student-friendly, academic.
- **Layout:** Centered content inside a light page background, with compact top navigation on authenticated screens.
- **Cards:** White surfaces, subtle lavender borders, soft shadows and rounded corners.
- **Buttons:** Purple gradient or solid purple primary buttons; white outlined secondary buttons.
- **Text:** Dark navy headings and near-black body text.
- **Icons:** Simple outline icons, predominantly purple; green for completed/success states.

The reference screenshots are compact desktop-oriented compositions. Desktop fidelity is the first priority, with responsive adaptation required for smaller screens.

---

## 3. Design Tokens

The following values are inferred from the screenshots and are implementation starting points. Tune them by screenshot comparison.

### 3.1 Colors

| Token | Suggested value | Use |
|---|---|---|
| `--color-primary` | `#5428C8` | Main buttons, active tabs, primary icons |
| `--color-primary-dark` | `#32147F` | Logo/brand emphasis, dark purple details |
| `--color-primary-light` | `#774CF0` | Gradients, progress bars, accents |
| `--color-lavender` | `#F1ECFF` | Soft backgrounds, selected states |
| `--color-page` | `#FAF9FF` | Page background |
| `--color-surface` | `#FFFFFF` | Cards and form surfaces |
| `--color-border` | `#D9D1F2` | Card and input borders |
| `--color-heading` | `#11113B` | Titles and headings |
| `--color-text` | `#20203A` | Body text |
| `--color-muted` | `#73718A` | Helper text and secondary labels |
| `--color-success` | `#16A34A` | Completed steps and success |
| `--color-warning` | `#F59E0B` | Medium-priority labels |
| `--color-danger` | `#DC2626` | Validation and error messages |

### 3.2 Typography

- Use **Poppins** if available; otherwise use a close sans-serif fallback such as Inter.
- Brand name: bold, compact, dark navy/purple.
- Main page headings: bold, dark navy.
- Card headings: semibold/bold.
- Field labels: semibold, compact.
- Body/helper text: regular weight, dark or muted.
- Keep typography hierarchy consistent across all screens.
- Avoid excessively large headings; the reference is compact and information-dense.

Suggested CSS font stack:

```css
font-family: "Poppins", "Inter", ui-sans-serif, system-ui, sans-serif;
```

### 3.3 Shape, spacing and elevation

Starting values; tune against the screenshots:

- Main card radius: `12px` to `16px`.
- Input radius: `6px` to `8px`.
- Button radius: `7px` to `9px`.
- Card border: `1px solid var(--color-border)`.
- Card shadow: very soft lavender-grey shadow, e.g. `0 2px 8px rgba(46, 25, 110, 0.08)`.
- Use consistent spacing multiples of `4px` or `8px`.
- Buttons and inputs should have consistent heights within each form.
- Avoid excessive whitespace compared with the reference.

### 3.4 Primary button treatment

- Purple fill/gradient.
- White semibold label.
- Subtle hover darkening.
- Visible keyboard focus.
- Disabled state visibly distinct.
- Loading state must not imply real backend processing; use demo wording when simulated.

### 3.5 Secondary button treatment

- White background.
- Lavender border.
- Dark navy/purple text.
- Subtle hover lavender background.

---

## 4. Shared Application Shell

Authenticated screens (screens 3–10) share a compact header:

- Left: graduation-cap icon and **ExamPrep AI** wordmark.
- Right: Home link/icon and user avatar/name with dropdown indicator, as visible in the relevant screenshots.
- White/light-lavender header background.
- Thin lavender bottom border.
- Header height and padding should remain consistent across screens.

Not every reference shows a persistent left sidebar. Do not add a large sidebar unless a later approved design explicitly requests it.

Use a consistent centered content container with a maximum width suitable for the reference proportions.

---

## 5. Screen-by-Screen Specification

## Screen 1 — Login / Sign In

**Reference:** `page_01.png`

### Layout

- Large rounded rectangular panel centered on a very light background.
- Two-column composition:
  - Left promotional/branding panel, approximately 55% of the panel width.
  - Right white login card, approximately 45%.
- Subtle lavender tint/gradient on the left.
- Thin lavender border and soft shadow around the outer panel.

### Left branding panel

- Top-left: graduation-cap icon + `ExamPrep AI`.
- Large multi-line heading: **AI-Powered Exam Preparation Assistant**.
- Short supporting copy explaining PYQ analysis and AI-generated answers based on SPPU syllabus.
- Illustration near the lower-right portion: laptop/book/graduation academic motif with SPPU reference.
- Three small feature items at the bottom:
  - PYQ Analysis
  - RAG Answers
  - Download PDF
- Use small purple line icons inside light lavender circular/square backgrounds.

### Right login card

- Heading: **Login to Your Account**.
- Email ID input.
- Password input with show/hide icon.
- Remember me checkbox.
- Forgot password link.
- Full-width purple `Login` button.
- Divider/short separator optional if needed by the screenshot.
- Footer text: `Don't have an account? Sign Up`.

### Interactions (frontend demo)

- Validate required fields and basic email format.
- Password visibility toggle.
- Remember-me checkbox.
- Sign Up link navigates to Screen 2.
- Successful login navigates to the authenticated academic details screen using the local backend session.

---

## Screen 2 — Sign Up / Create Account

**Reference:** `page_02.png`

### Layout

- Same outer panel, palette, border, radius and shadow as Screen 1.
- Brand wordmark at top-left.
- Two-column composition:
  - Left: friendly student-at-laptop illustration with checklist/academic motif.
  - Right: white signup card.
- Keep illustration and card vertically centered.

### Signup card

- Heading: **Create Your Account**.
- Full Name input.
- Email ID input.
- Password input with visibility toggle.
- Confirm Password may be included only if it does not materially change the reference; the supplied screenshot shows Full Name, Email ID and Password.
- Full-width purple `Sign Up` button.
- Footer: `Already have an account? Login`.

### Interactions

- Required-field validation.
- Basic email validation.
- Password validation and matching if confirm-password field is implemented.
- Login link returns to Screen 1.
- Successful signup creates a local backend account and navigates to Screen 1 to log in.

---

## Screen 3 — Fill Academic Details

**Reference:** `page_03.png`

### Layout

- Authenticated application header with ExamPrep AI on left and Home/user profile on right.
- Large white card inside a light lavender page.
- Card begins with a graduation-cap illustration/icon.
- Heading: **Set Your Academic Details**.
- Helper text: `Select the required information to generate subject-wise important questions.`
- Two-column form layout on desktop.

### Fields

- Name (pre-fill from signup/login demo state where available).
- Year / Academic Year (FE, SE, TE, BE as applicable).
- Branch / Department.
- Pattern.
- Semester.
- Subject.

The screenshot visually shows Name, Year, Branch/Department and Subject. Pattern and Semester are project requirements and should be added carefully without breaking the reference layout; they may be placed as additional compact fields or revealed in a second row.

### Dynamic behavior

- Branch dropdown supports all initial branches:
  - FE – First Year Engineering
  - AIDs – Artificial Intelligence and Data Science
  - AIML – Artificial Intelligence and Machine Learning
  - CIVIL – Civil Engineering
  - COMP – Computer Engineering
  - ENTC – Electronics and Telecommunication
  - ELECTRICAL – Electrical Engineering
  - ELECTRONICS & COMP – Electronics and Computer Engineering
  - IT – Information Technology
  - MECH – Mechanical Engineering
  - ROBOTICS – Robotics Engineering
- Academic year options must be configurable and data-dependent.
- Pattern, semester and subject options should depend on available mock data and prior selections.
- Do not hardcode only AIDs or Big Data Analytics as the only valid option.
- If real subject metadata is not yet available, use clearly labelled demo options and keep the data in a separate mock-data file.

### Primary action

- Centered purple button: **Submit & Analyse PYQs** with right arrow.
- For this frontend phase, it navigates to Screen 4 and starts a simulated progress state.

---

## Screen 4 — Analysing PYQs (Processing)

**Reference:** `page_04.png`

### Layout

- Same authenticated header.
- Large white rounded card centered in the content area.
- Central purple document-with-search icon.
- Heading: **Please Wait, We are Analysing the PYQ's ...**
- Four processing steps, vertically listed:
  1. Reading Question Papers
  2. Identifying & Grouping Questions
  3. Calculating Frequency & Priority
  4. Mapping with Syllabus
- Completed steps use green check icons.
- Active/pending steps use small lavender/purple spinner indicators.
- Horizontal progress bar near bottom with percentage label.

### Frontend-only behavior

- Use a deterministic simulated sequence/timer for the demo only.
- Clearly treat it as a UI simulation; do not imply real PDF analysis is happening.
- On completion, navigate to Screen 5.
- Provide a graceful error/retry visual state if desired, but do not invent backend errors.

---

## Screen 5 — Generated Questions (Review & Verify)

**Reference:** `page_05.png`

### Layout

- Authenticated header.
- Large white card with rounded corners and subtle shadow.
- Heading: **Important Questions for [Selected Subject]**.
- Metadata line:
  - Branch
  - Year
  - Pattern
  - Papers Analysed
- Two horizontal tabs:
  - **Section A – PYQ Based (count)**
  - **Section B – Syllabus Based (count)**
- Table-like question list.

### Table columns

- #
- Question
- Marks
- Frequency
- Select

### Question row

- Question number.
- Question text.
- Marks.
- Frequency as `x / y (z%)`.
- Checkbox.

### Behavior

- Tabs switch between the two mock question groups.
- Checkboxes select/deselect questions.
- Selected count is maintained.
- Use illustrative mock questions only and label the dataset as demo in code/data.
- Section B must be called syllabus-based practice questions, not guaranteed predictions.
- Preserve frequency/source fields as mock data until real analysis exists.

---

## Screen 6 — Select Questions & Generate Answers

**Reference:** `page_06.png`

### Layout

- Same authenticated header.
- Main content arranged in two columns:
  - Left compact **Analysis Summary** card.
  - Right wider **Selected Questions** card.
- Bottom actions aligned to the right.

### Analysis Summary card

Display:
- Total Questions
- PYQ Questions
- Syllabus Questions
- Selected Questions

Each metric has a small colored icon and a count.

### Selected Questions card

- Heading: **Selected Questions (count)**.
- List selected question rows.
- Green checked icon for selected questions.
- Question text and marks aligned to the right.
- Subtle row dividers.

### Actions

- Secondary button: **Edit Selection** — return to Screen 5.
- Primary button: **Generate Answers with AI** with right arrow — navigate to Screen 7.

### Behavior

- Counts must derive from actual frontend selection state.
- Preserve selected questions while navigating between Screens 5 and 6.

---

## Screen 7 — Generating AI Answers (RAG)

**Reference:** `page_07.png`

### Layout

- Same authenticated header.
- Large centered white rounded card.
- Large purple AI-chip illustration/icon.
- Heading: **Generating Answers using RAG (Retrieval-Augmented Generation)**.
- Four status rows:
  1. Retrieving relevant study material
  2. Generating answer (Q1 / total)
  3. Generating answer (Q2 / total)
  4. Compiling final document
- Green checks for completed steps.
- Purple/lavender animated indicators for active steps.
- Progress bar and percentage at bottom.

### Frontend-only behavior

- Simulate retrieval/generation stages using mock state.
- Add explicit demo-only wording where appropriate, e.g. `Demo generation — backend not connected`.
- Do not call an LLM or retrieve actual RAG content.
- On completion, navigate to Screen 8.

---

## Screen 8 — Generated Answers (Preview)

**Reference:** `page_08.png`

### Layout

- Authenticated header with ExamPrep AI brand.
- Main white rounded card.
- Heading: **Generated Answers (total Questions)**.
- Scrollable answer content area with visible scrollbar.
- Accordion-style question headings.

### Answer panel

Each question section should display:
- Question text.
- Marks, e.g. `(8 Marks)`.
- Expand/collapse chevron.
- `Answer:` label.
- Numbered headings and bullet points.
- Relevant examples or diagrams where mock content is available.

### Content behavior

- Use clearly identified illustrative answers.
- Keep answer length proportional to marks in the mock data.
- Accordion panels should be keyboard accessible.
- Keep the answer area scrollable without making the whole page excessively long.

---

## Screen 9 — Final Document Ready

**Reference:** `page_09.png`

### Layout

- Minimal centered white success card on a very light background.
- Thin lavender border and soft shadow.
- Large green circular check icon.
- Heading: **Answers Generated Successfully!**
- Supporting message: `All selected questions have been answered and compiled into a document.`

### Actions

- Primary purple button: **Create & Download PDF** with download icon.
- Secondary outlined button: **View Answers** with eye icon.

### Behavior

- `View Answers` returns to Screen 8.
- For this frontend-only phase, primary action can generate a client-side demonstration PDF only if a suitable frontend PDF approach is approved. Otherwise show a clearly labelled demo action and defer actual PDF generation.
- Never show a successful download confirmation unless a file was actually created/downloaded.

---

## Screen 10 — Downloaded PDF Sample

**Reference:** `page_10.png`

### Intended PDF appearance

This screen is a sample of the final PDF document, not a conventional dashboard screen.

The PDF page should visually contain:

1. Centered graduation-cap logo and **ExamPrep AI**.
2. Centered purple title: **SPPU Exam Preparation – Model Answers**.
3. Student academic metadata:
   - Branch
   - Year
   - Pattern
   - Subject
4. Thin horizontal divider.
5. Question heading with marks aligned on the right.
6. `Answer:` label.
7. Numbered section headings.
8. Bullet-point explanations.
9. Relevant diagrams where available.

### Example shown in the supplied reference

- Branch: Artificial Intelligence and Data Science
- Year: BE
- Pattern: 2019 Pattern
- Subject: Big Data Analytics (Elective)
- Example question: Explain Hadoop Architecture with a neat diagram. (8 Marks)

These values are illustrative visual content only. Do not treat them as the only valid subject or question.

### Frontend-only behavior

- Show a PDF-like preview or a real sample PDF only if generated successfully.
- Ensure the browser download action downloads an actual file before displaying success.
- Actual backend ReportLab PDF generation is deferred to the later integration phase.

---

## 6. Navigation and Frontend State

Use a client-side router such as React Router.

Suggested routes:

```text
/login
/signup
/academic-details
/pyq-analysis
/questions
/select-questions
/generating-answers
/answers-preview
/document-ready
/pdf-preview
```

### State to maintain

- Demo user profile.
- Academic selection.
- Active question tab.
- Selected question IDs.
- Generated mock answers.
- Current UI processing step/progress.
- PDF creation/download status.

Use React state and an appropriate lightweight shared state solution (Context or Zustand) if needed. Do not add unnecessary state-management complexity.

Persist only small demo preferences/session state in browser storage if useful. Do not store raw PDFs or the academic dataset in browser `localStorage`.

---

## 7. Suggested Frontend Component Structure

One possible structure:

```text
frontend/
├── public/
│   └── assets/
│       ├── logo.svg
│       ├── login-illustration.svg
│       └── signup-illustration.svg
├── src/
│   ├── app/
│   │   ├── App.jsx
│   │   └── router.jsx
│   ├── components/
│   │   ├── common/
│   │   │   ├── Button.jsx
│   │   │   ├── Input.jsx
│   │   │   ├── Select.jsx
│   │   │   ├── Card.jsx
│   │   │   ├── ProgressBar.jsx
│   │   │   └── StepIndicator.jsx
│   │   ├── layout/
│   │   │   ├── AuthLayout.jsx
│   │   │   └── AppHeader.jsx
│   │   ├── questions/
│   │   │   ├── QuestionTable.jsx
│   │   │   ├── QuestionRow.jsx
│   │   │   └── QuestionTabs.jsx
│   │   └── answers/
│   │       ├── AnswerAccordion.jsx
│   │       └── AnswerPreview.jsx
│   ├── pages/
│   │   ├── LoginPage.jsx
│   │   ├── SignupPage.jsx
│   │   ├── AcademicDetailsPage.jsx
│   │   ├── PyqAnalysisPage.jsx
│   │   ├── QuestionsPage.jsx
│   │   ├── SelectQuestionsPage.jsx
│   │   ├── GeneratingAnswersPage.jsx
│   │   ├── AnswersPreviewPage.jsx
│   │   ├── DocumentReadyPage.jsx
│   │   └── PdfPreviewPage.jsx
│   ├── data/
│   │   ├── branches.js
│   │   ├── mockSubjects.js
│   │   ├── mockQuestions.js
│   │   └── mockAnswers.js
│   ├── context/
│   │   └── ExamPrepContext.jsx
│   ├── styles/
│   │   ├── tokens.css
│   │   └── global.css
│   └── main.jsx
├── package.json
└── vite.config.js
```

This is a suggested structure, not permission to overwrite an existing setup. Inspect the current workspace first and adapt safely.

---

## 8. Responsive Behavior

The supplied reference is desktop-first.

### Desktop

- Preserve the two-column login/signup layouts.
- Use two-column academic form.
- Keep the question table and summary/selection cards side by side.
- Keep content widths, padding and spacing close to reference.

### Tablet

- Reduce outer margins and card padding.
- Allow two-column forms to wrap when needed.
- Keep question columns readable; use horizontal scrolling only if necessary.

### Mobile

- Stack login/signup columns vertically.
- Stack academic fields into one column.
- Make question rows/cards readable without clipping.
- Stack summary and selected questions.
- Keep primary actions full-width where appropriate.
- Ensure answer accordions and PDF preview remain usable.

Responsive changes must preserve the visual identity rather than introduce a different design.

---

## 9. Accessibility and Interaction Requirements

- Use semantic HTML elements and associated labels for form inputs.
- Provide keyboard focus indicators.
- Ensure buttons and links are keyboard accessible.
- Use accessible labels for icon-only controls.
- Use sufficient contrast for text and controls.
- Provide validation messages near relevant fields.
- Use accessible accordion semantics and expanded-state attributes.
- Do not rely on color alone to communicate priority or processing status.

---

## 10. Mock Data and Demo Constraints

The frontend phase should be functional as a UI prototype, but it must be honest about what is simulated.

- Use mock data stored in frontend data files.
- Keep mock data separate from UI components.
- Label demo-only analysis and generation states.
- Do not scan or parse the raw Syllabus/PYQ folders.
- Do not fabricate actual analysis findings.
- Do not connect to an LLM, RAG index, database or backend yet.
- Use realistic loading and empty/error states without claiming real processing.
- Do not claim a PDF was downloaded unless an actual browser download occurred.

---

## 11. Visual QA / Acceptance Checklist

Before asking the owner to approve a screen, check:

- [ ] Overall composition resembles the corresponding reference.
- [ ] Purple/white palette and typography are consistent.
- [ ] Card size, radius, border and shadow are close.
- [ ] Alignment, spacing and form proportions are close.
- [ ] Button sizes, colors and labels match.
- [ ] Icons are visually consistent and correctly aligned.
- [ ] Header and navigation are consistent on authenticated pages.
- [ ] Interactions work with mock data.
- [ ] No unrelated dashboard/sidebar redesign has been introduced.
- [ ] No raw academic files were modified or processed.
- [ ] Desktop screenshot has been compared against the supplied reference.
- [ ] Responsive behavior has been checked.

### Screen approval workflow

Implement one screen at a time:

1. Explain which screen will be implemented.
2. Implement only that screen and required shared components.
3. Run the local development server.
4. Capture a screenshot at a comparable viewport size.
5. Compare it with the reference image.
6. Fix visual differences.
7. Show the result and wait for owner approval.

Do not silently proceed through all ten screens in one implementation pass.

---

## 12. Definition of Done for the Frontend Phase

The frontend phase is complete when:

- All ten routes/screens exist.
- The visual style closely follows the supplied references.
- Student navigation through the full demo journey works.
- Academic selections and question selections are maintained in frontend state.
- Loading/generation states are clearly simulated.
- Answer preview displays mock answer content.
- PDF preview/download behavior is honest and functional for the implemented demo.
- The app runs locally.
- No backend, OCR, PYQ analysis, RAG or LLM processing has been introduced.
- Original Syllabus and University Question Papers folders remain untouched.

**End of UI Design Specification.**
