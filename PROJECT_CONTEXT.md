# PROJECT_CONTEXT.md
## AI-Powered Intelligent HR Resume Screening & Recruitment Automation System

> **Version:** 2 (revised for a 24-hour MVP)
> **Status:** Architecture approved. MVP roadmap revised. **Waiting for approval to start Phase 1.**
> **Rule:** Do not change the architecture without updating this file and telling the developer.
> **Purpose:** Paste this file at the start of any new Claude chat so work continues with the same architecture.

---

## 0. HOW TO USE THIS FILE (Claude Free + 24-hour deadline)

1. Start each chat with: *"Read PROJECT_CONTEXT.md. We are on Phase X, Step Y. Do only that step."*
2. Ask for **one step per message** (3 to 5 complete files). Never ask for the whole project.
3. After each step: run its test, `git commit`, tick the box in **Section 18**.
4. If a step fails twice, paste the exact error message. Do not rewrite working files.
5. Respect the **cut line** (Section 14.3). If you are behind at a checkpoint, cut in that order. Do not improvise.

---

## 1. PROJECT SUMMARY

An HR manager uploads many resumes (PDF/DOCX) and a Job Description (JD). The system:

1. Extracts text from every resume and converts it into structured JSON.
2. Converts the JD into structured JSON.
3. Compares each candidate to the job (skills, experience, education, responsibilities).
4. Produces an explainable score and a ranking.
5. Lets HR review, approve, reject, override, and comment.
6. Sends selection/rejection emails via SMTP **only after explicit HR confirmation**.

### Golden rules (never break these, in the MVP or later)
- The system is a **decision-support tool**. HR makes every final decision.
- A score is an **estimated requirement-alignment indicator**, not a prediction of job performance.
- **Never use** age, gender, religion, ethnicity, nationality, disability, marital status, photo, or proxies (for example name, address, graduation year used to guess age).
- **Never invent** candidate data. Missing means `null` or "not evidenced".
- **Never send an email** without explicit HR confirmation. **Never mark an email `sent`** unless SMTP confirmed success.
- **No fake results** in the real screening flow. If the LLM is unavailable, the screening fails with a clear message.

---

## 2. MVP SCOPE DECISION

### 2.1 In the 24-hour MVP (must be functional)

| Priority | Feature | Notes |
|----------|---------|-------|
| P1 | PDF/DOCX **bulk upload** | Drag-and-drop, multi-select, type/size/magic-byte validation, duplicate detection, per-file results, partial-failure safe |
| P1 | **Resume text extraction** | `pypdf` 7.2.0 (`from pypdf import PdfReader`), python-docx, regex (email/phone). Scanned PDF → status `needs_ocr` with message |
| P1 | **Job Description input** | Manual entry form |
| P1 | **Groq LLM integration** | LangChain + Pydantic structured output; JD → JSON, resume → JSON |
| P1 | **Resume–JD matching** | Alias matching + Sentence-Transformer embeddings + one LLM judgment per candidate |
| P1 | **Explainable scoring and ranking** | Weighted, configurable weights, evidence, "not evidenced" wording |
| P1 | **React HR dashboard** | 6 pages (Section 11) |
| P1 | **HR approve / reject / needs-review / override / comment** | Stored separately from AI results |
| P1 | **Basic LangGraph workflow** | StateGraph, shared state, nodes, conditional edges, error handling (Section 9) |
| P2 | **Basic SMTP email** | Preview → HR confirms → send → log. *Only if time permits (Phase 5)* |

### 2.2 Simplifications used in the MVP (architecture stays the same)

| Simplification | Why it is safe |
|----------------|----------------|
| `models.py` and `schemas.py` are **single files** (later split into packages) | Same layers, fewer files to generate and debug |
| Scoring and email "agents" are **plain services**, not LLM agents | They need no LLM. Less risk, same behaviour |
| LangGraph graph runs from start to "awaiting HR review" and **ends**. HR decisions arrive via REST | Avoids `interrupt()` and checkpointer complexity in 24h. Human approval is still enforced (Section 9.3) |
| Score weights are set on the **Start Screening** panel (default 30/25/20/15/10, must total 100), saved with the session | "Configurable" is met without a Settings page |
| Company name and HR name come from `.env` | No settings table or page needed |
| Email templates are constants in `email_service.py` | No LLM-written emails, no template editor |
| One email step: **Preview → "Approve and send" → log** | Still explicit HR approval |
| FastAPI `BackgroundTasks` + frontend polling | No Celery, Redis, or queues |

### 2.3 Deferred (all kept as future enhancements, see Section 15)
Authentication · OCR · PostgreSQL · advanced analytics · Settings page · History page · LangGraph `interrupt()` + checkpointer · draft editing and bulk email approval · template editor · Gemini switch · JD file upload · job edit/delete · re-parse · full docs folder · extended tests.

---

## 3. TECHNICAL PROBLEMS AND DECISIONS

| # | Issue | Decision |
|---|-------|----------|
| 1 | **Groq free tier rate limits** | Process resumes **sequentially** in one background task, retry with backoff, show per-resume failure, trim very long resumes. About 2 LLM calls per resume + 1 for the JD |
| 2 | **Model names change** | `LLM_MODEL` is in `.env`. **Step 2.1 verifies a current model that supports structured output/JSON** before any AI code |
| 3 | **Background task + `--reload`** | `uvicorn --reload` restarts the server on file save and kills a running screening. Run **without `--reload`** when testing screening |
| 4 | **SQLite "database is locked"** | WAL mode, short DB sessions, one screening at a time |
| 5 | **Gmail SMTP** | Needs 2-Step Verification + 16-character **App Password**. Test first with a fake local SMTP server |
| 6 | **Scanned PDFs** | Detect "almost no text" → `needs_ocr`. OCR is a later plug-in behind the same parser function |
| 7 | **Personal identifiers → bias risk** | Matching/scoring receives only **de-identified structured fields**. Name, email, phone, address never reach the matching prompt |
| 8 | **LLM-written emails can hallucinate** | Fixed templates with placeholders only |
| 9 | **Real resumes are private** | Use **synthetic** resumes (we create them in Step 1.4) |
| 10 | **`sentence-transformers` installs PyTorch (large)** | Use `all-MiniLM-L6-v2` on CPU. **Time-box: 20 minutes.** If the install fails, use the fallback in Section 10.4 and continue |
| 11 | **Package versions** | Not pinned from memory. Install, test, then `pip freeze` in Step 1.1 and again after Phase 2 |
| 12 | **Frontend–backend mismatch risk** | API contract in Section 8 is frozen. Any change updates this file first |

---

## 4. TECHNOLOGY STACK (approved, unchanged)

| Layer | Tools |
|-------|-------|
| Frontend | React + Vite, Tailwind CSS, Axios, React Router, Recharts |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy |
| AI | LangChain, LangGraph, Groq API |
| Matching | Sentence Transformers, scikit-learn |
| Documents | `pypdf` 7.2.0 (`from pypdf import PdfReader`), python-docx, regex |
| Database | SQLite + local file storage (PostgreSQL later) |
| Email | `smtplib` over SMTP |

Not used in the MVP: authentication, OCR, PostgreSQL, Docker, Celery/Redis, vector DBs, paid services.

**PDF parsing:** `pypdf` 7.2.0 only. PyMuPDF (`pymupdf` / `fitz`) is removed from the project and must not appear in any future code, imports or `backend/requirements.txt`.

---

## 5. SYSTEM ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────┐
│                 FRONTEND (React + Vite)                     │
│ Dashboard | Jobs | Screening(Upload) | Results | Candidate  │
│                      | Email Logs                           │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP / JSON (Axios)
┌───────────────────────────▼─────────────────────────────────┐
│                  BACKEND (FastAPI)                          │
│   api/  ───►  services/  ───►  parsers/  (PDF, DOCX, regex) │
│                  │                                          │
│                  ├──► workflows/screening_graph.py (LangGraph)
│                  │        └──► agents/ (LangChain chains)    │
│                  │               ├──► Groq LLM              │
│                  │               └──► Embeddings (MiniLM)   │
│                  ├──► scoring_service (pure math)           │
│                  └──► email_service ──► SMTP                │
│                  │                                          │
│            SQLAlchemy ──► SQLite     File storage: uploads/ │
└─────────────────────────────────────────────────────────────┘
```

### Layer rules
- **`api/`**: receive, validate, call a service, return JSON. No business logic.
- **`services/`**: business logic. Calls parsers, agents, DB.
- **`agents/`**: small LangChain "prompt → model → Pydantic" functions. One job each.
- **`workflows/`**: the LangGraph graph. Nodes call agents/services. No duplicated logic.
- **`parsers/`**: pure functions (file in, text out). No DB, no LLM.
- **`models.py`** = DB tables. **`schemas.py`** = API/LLM data shapes. Kept separate on purpose.

---

## 6. FINAL MVP FOLDER STRUCTURE

```
ai-hr-resume-screening/
├── PROJECT_CONTEXT.md
├── README.md
├── .gitignore
├── sample_data/
│   ├── sample_job_description.txt
│   └── resumes/                      # SYNTHETIC resumes only (PDF + DOCX)
│
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── pytest.ini
│   ├── storage/                      # git-ignored
│   │   ├── uploads/                  # resume files (random UUID names)
│   │   └── db/                       # hr_screening.db
│   ├── app/
│   │   ├── main.py                   # app, CORS, routers, startup, /health
│   │   ├── core/
│   │   │   ├── config.py             # reads .env
│   │   │   └── database.py           # engine, session, WAL, create tables
│   │   ├── models.py                 # all 9 tables
│   │   ├── schemas.py                # all Pydantic schemas (API + LLM output)
│   │   ├── prompts.py                # JD, resume, matching prompts
│   │   ├── utils.py                  # file checks, hashing, text trim, de-identify, skill aliases
│   │   ├── api/
│   │   │   ├── jobs.py
│   │   │   ├── resumes.py
│   │   │   ├── screening.py
│   │   │   ├── candidates.py         # candidate detail + HR decision
│   │   │   ├── emails.py
│   │   │   └── dashboard.py
│   │   ├── services/
│   │   │   ├── resume_service.py     # validate, store, extract, duplicates
│   │   │   ├── llm_service.py        # builds Groq chat model, retry/backoff
│   │   │   ├── embedding_service.py  # MiniLM + cosine similarity
│   │   │   ├── scoring_service.py    # weighted scoring + explanation
│   │   │   ├── screening_service.py  # create session, run graph, progress
│   │   │   └── email_service.py      # templates, preview, SMTP send, logs
│   │   ├── agents/
│   │   │   ├── jd_agent.py           # JD text -> StructuredJD
│   │   │   ├── resume_agent.py       # resume text -> ParsedResume
│   │   │   └── matching_agent.py     # candidate vs JD -> MatchAnalysis
│   │   ├── workflows/
│   │   │   └── screening_graph.py    # state + nodes + routing + compile
│   │   └── parsers/
│   │       ├── document_parser.py    # PDF + DOCX extraction (+ OCR hook)
│   │       └── regex_extractors.py   # email, phone
│   └── tests/
│       ├── conftest.py
│       ├── test_files_and_parsing.py
│       ├── test_scoring.py
│       └── test_api_flow.py
│
└── frontend/
    ├── package.json  vite.config.js  tailwind.config.js  postcss.config.js
    ├── index.html    .env.example    # VITE_API_BASE_URL only
    └── src/
        ├── main.jsx  App.jsx  index.css
        ├── layouts/MainLayout.jsx    # sidebar + top bar
        ├── pages/
        │   ├── DashboardPage.jsx
        │   ├── JobsPage.jsx          # list + create form (modal)
        │   ├── ScreeningPage.jsx     # select job, upload, weights, start, progress
        │   ├── ResultsPage.jsx       # ranked table
        │   ├── CandidateDetailPage.jsx  # scores + HR decision + email
        │   └── EmailLogsPage.jsx
        ├── components/
        │   ├── ui.jsx                # Button, Card, Badge, Spinner, ErrorAlert, EmptyState, Modal
        │   ├── DropZone.jsx
        │   ├── CandidateTable.jsx
        │   └── ScoreBreakdown.jsx
        ├── services/api.js           # Axios instance + all API calls
        └── hooks/usePolling.js
```

**Later splits (no behaviour change):** `models.py` → `models/`, `schemas.py` → `schemas/`, add `docs/`, History/Settings pages, `ocr_parser.py`, `checkpointer.py`, `routing.py`.

---

## 7. DATABASE SCHEMA (9 tables, SQLite, PostgreSQL-compatible)

All tables have `id` (PK), `created_at`, `updated_at`. All foreign keys indexed.

**jobs**: `title`, `raw_description`, `required_skills_input` (JSON), `preferred_skills_input` (JSON), `min_experience_years`, `education_requirement`, `responsibilities_input` (JSON), `structured_jd` (JSON, validated), `jd_analysis_status` (`pending/done/failed`), `jd_error`.

**candidates**: `full_name` (null), `email` (null), `phone` (null), `is_deleted`.

**resumes**: `candidate_id` FK, `job_id` FK, `original_filename`, `stored_filename` (UUID), `file_type` (`pdf/docx`), `file_size_bytes`, `file_hash` (SHA-256), `parse_status` (`text_extracted / needs_ocr / failed / parsed`), `parse_error`. **Unique (job_id, file_hash)** = duplicate detection.

**resume_parsed_data**: `resume_id` FK (unique), `raw_text`, `structured_data` (JSON, validated `ParsedResume`), `llm_model_used`.
`ParsedResume` fields: `full_name, summary, technical_skills, soft_skills, education[], experience[], years_of_experience, certifications[], projects[], technologies[], achievements[]`. Unknown values are `null`/`[]`.

**screening_sessions**: `job_id` FK, `status` (`created / running / awaiting_hr_review / failed`), `total_resumes`, `processed_count`, `failed_count`, `current_step`, `weights_snapshot` (JSON), `llm_model_used`, `error_message`, `started_at`, `finished_at`.

**screening_results** (AI recommendation, one per resume per session): `session_id` FK, `resume_id` FK, `candidate_id` FK, `rank`, `ai_recommendation` (`recommended / needs_review / low_alignment`), `matched_skills` (JSON with evidence + match type), `missing_required_skills` (JSON, "not evidenced"), `missing_preferred_skills`, `relevant_experience`, `relevant_projects`, `education_alignment`, `strengths`, `potential_gaps`, `explanation`, `status` (`completed/failed`), `error_message`. **Unique (session_id, resume_id).**

**candidate_scores**: `screening_result_id` FK (unique), `required_skills_score`, `experience_score`, `education_score`, `responsibilities_score`, `preferred_skills_score`, `overall_score` (indexed), `weights_used` (JSON), `flags` (JSON, e.g. `experience_not_evidenced`).

**hr_decisions** (append-only; never edits AI tables): `screening_result_id` FK, `decision` (`approved / rejected / needs_more_review`), `is_override` (computed by server), `comment` (internal only, never emailed), `decided_by` (`"hr_user"`), `decided_at`. Current decision = latest row.

**email_logs**: `screening_result_id` FK, `candidate_id` FK, `email_type` (`selection/rejection`), `to_address`, `subject`, `body`, `status` (`sent/failed`), `approved_at`, `sent_at` (only after SMTP success), `error_message`.

**Indexes:** `resumes(job_id, file_hash)` unique, `screening_results(session_id, rank)`, `candidate_scores(overall_score)`, `hr_decisions(screening_result_id, decided_at)`, `email_logs(status)`.

**Retention (MVP):** `DELETE /api/candidates/{id}` removes the candidate, parsed data, results, and the file on disk (email logs keep metadata, body blanked). Auto-purge is a future item.

---

## 8. BACKEND API (frozen contract)

**Response format:** `{ "success": true, "data": {...}, "error": null, "meta": {"page":1,"page_size":20,"total":57} }`
**Error format:** `{ "success": false, "data": null, "error": {"code":"INVALID_FILE_TYPE","message":"Only PDF and DOCX files are allowed."} }`. Raw stack traces are never returned.

### 8.1 MVP endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | API, DB, Groq key present, SMTP configured (booleans only, never values) |
| POST | `/api/jobs` | Create job (status `pending` → JD analysis runs in Phase 2) |
| GET | `/api/jobs` | List jobs (paginated) |
| GET | `/api/jobs/{job_id}` | Job + structured JD |
| POST | `/api/resumes/upload` | Multipart: `job_id` + files. Returns **per-file** result: `accepted / duplicate / rejected (+reason)`; extraction status |
| GET | `/api/resumes` | List (filter `job_id`, `parse_status`). **No raw text** |
| GET | `/api/resumes/{resume_id}/file` | Original resume for HR review (by ID only, from uploads folder) |
| POST | `/api/screening/start` | Body: `job_id`, optional `weights`. Returns `session_id` (202). 400 if no extracted resumes or LLM not configured |
| GET | `/api/screening` | Recent sessions (powers dashboard "recent activity") |
| GET | `/api/screening/{session_id}` | Status + progress (`processed_count/total`, `current_step`) |
| GET | `/api/screening/{session_id}/results` | Ranked results, score desc, paginated |
| GET | `/api/candidates` | List candidates |
| GET | `/api/candidates/{candidate_id}` | Parsed data, scores, explanation, decision history |
| POST | `/api/candidates/{candidate_id}/decision` | Body: `screening_result_id`, `decision`, `comment` |
| DELETE | `/api/candidates/{candidate_id}` | Retention/deletion |
| GET | `/api/dashboard/stats` | Stat cards + score distribution + top 5 + recent sessions |
| GET | `/api/emails/preview` | Query: `screening_result_id`. Returns the exact email text |
| POST | `/api/emails/send` | Body: `screening_result_id`, `confirm: true`. Server rules in Section 9.3 |
| GET | `/api/emails/logs` | Email log (paginated) |

Automatic docs: `http://localhost:8000/docs`.

### 8.2 Validation (MVP)
Extensions `.pdf/.docx` **plus magic-byte check** · max size (default 5 MB) · max files per request (default 50) · empty/corrupt files rejected per file · random stored filenames (no path traversal) · one bad file never fails the batch.

---

## 9. LANGCHAIN AND LANGGRAPH

### 9.1 LangChain (3 small chains)

| Chain | Input | Output (Pydantic) |
|-------|-------|-------------------|
| `jd_agent` | JD text + HR fields | `StructuredJD` |
| `resume_agent` | cleaned resume text + regex hints | `ParsedResume` |
| `matching_agent` | **de-identified** `ParsedResume` + `StructuredJD` + embedding evidence | `MatchAnalysis` |

Each is **prompt → Groq chat model → Pydantic structured output**. On validation failure: retry once with the error message, then mark that item failed. Prompts always state: *"Use only the given text. If absent, return null. Never infer protected characteristics."*

### 9.2 LangGraph MVP workflow

**State (`ScreeningState`):** `session_id, job_id, structured_jd, resume_ids, parsed_resumes, match_results, scores, ranking, errors, status`. (Fields for HR finalization are added later.)

```
START → init → analyze_jd ──(error)─────────────► fail → END
                  │
                  ▼
            parse_resumes ──(none parsed)─────────► fail → END
                  │
                  ▼
           match_candidates
                  │
                  ▼
           score_and_rank
                  │
                  ▼
        await_hr_review  (sets status = awaiting_hr_review)
                  │
                  ▼
                 END
```

| Node | Role | What it does |
|------|------|--------------|
| `init` | HR Orchestrator | Loads session/job/resumes, sets `running` |
| `analyze_jd` | JD Analysis Agent | Uses/creates validated `StructuredJD` |
| `parse_resumes` | Resume Analysis Agent | Per resume: LLM extraction → validate → save. Per-resume try/except; failures recorded and skipped |
| `match_candidates` | Candidate Matching Agent | Per candidate: alias + embeddings + one LLM call |
| `score_and_rank` | Scoring Agent | `scoring_service` math → save → rank |
| `await_hr_review` | HR Review Node | Marks session ready for HR. **No autonomous action follows** |
| `fail` | Error handling | Saves the error, status `failed` |

Progress is written to `screening_sessions` after every resume, so the UI progress bar is real.

### 9.3 Human-approval safeguards (kept in the MVP)
- The graph **never** sends email or records a hiring decision.
- HR decisions are written only through `POST /api/candidates/{id}/decision`.
- `POST /api/emails/send` is refused unless **all** are true: latest HR decision is `approved` or `rejected` · `confirm == true` (sent from the UI's "Approve and send" button after the HR sees the exact text) · candidate has an email address · SMTP is configured · no `sent` log already exists for that result and type.
- Status is `sent` only after SMTP returns success; otherwise `failed` with the error.
- Selection email only for `approved`, rejection email only for `rejected`. `needs_more_review` can never be emailed.

### 9.4 Future LangGraph (Section 15)
Replace `await_hr_review` with `interrupt()` + SQLite checkpointer (`thread_id = session_id`), add `POST /api/screening/{id}/finalize`, conditional routing to `draft_selection_emails` / `draft_rejection_emails` / `mark_needs_review`. **Verify exact LangGraph names against the installed version's docs before coding.**

---

## 10. SCORING ENGINE

### 10.1 Default weights (editable on the Start Screening panel; must total 100)
Required skills 30 · Relevant experience 25 · Responsibilities alignment 20 · Education 15 · Preferred skills 10.
`overall = Σ(component_score × weight) / 100`, each component 0–100. Weights are saved with the session (`weights_snapshot`).

### 10.2 Components
1. **Required / Preferred skills:** for each JD skill: alias-normalize, then exact/alias match in resume skills, technologies, experience → credit 1.0 · else embedding similarity: high → semantic match (0.8) · borderline → the single per-candidate LLM call judges it (0.5 if supported) · low → **not evidenced** (0). Each match keeps a short **evidence snippet**.
2. **Experience:** `min(relevant_years / required_years, 1) × 100`. If years cannot be supported by dates, the score is 0 **and** flag `experience_not_evidenced` is shown for HR. Never guessed. If the JD has no minimum, the LLM judges role relevance.
3. **Education:** degree level (diploma < bachelor < master < PhD) vs requirement; one level below = partial; field relevance by the LLM. No requirement = 100.
4. **Responsibilities:** each JD responsibility vs best-matching experience/project bullet by embeddings, averaged and scaled; the LLM supplies a short justification.
5. **AI recommendation bands:** ≥ 75 `recommended` · 50–74 `needs_review` · < 50 `low_alignment` (constants; configurable later).
6. **Explanation:** built from the numbers and evidence so HR can verify every sentence.

### 10.3 Fairness (always on)
Matching input excludes name, email, phone, address, photo, DOB, gender, nationality, marital status. No graduation-year or employment-gap inference. The UI always shows: *"Score estimates alignment with job requirements. It is not a prediction of job performance. Final decisions are made by HR."*

### 10.4 Embedding fallback (only if the 20-minute install time-box is exceeded)
Skip embeddings. Skills use alias/exact match plus the LLM's judgment for the rest; responsibilities use LLM judgment only. The result shows the flag `semantic_similarity_unavailable`. Re-enable later without changing any other file.

---

## 11. FRONTEND MVP PAGES

Sidebar: **Dashboard · Jobs · Screening · Emails**. Responsive; collapses on small screens. A footer notice shows the Section 10.3 disclaimer. Every page has loading, error, and empty states.

| Route | Page | Contents |
|-------|------|----------|
| `/` | Dashboard | Stat cards: total resumes, processed candidates, awaiting review, approved, rejected, average score · score-distribution bar chart (Recharts) · top 5 candidates · recent screening sessions (links to results) |
| `/jobs` | Jobs | Job table + "New Job" modal: title, JD text, required skills, preferred skills, min experience, education, responsibilities. Shows JD analysis status and structured result |
| `/screening` | Screening | Select job → drag-and-drop zone (multi-select) → validation messages, upload progress, duplicate warnings, per-file extraction status → weights panel (live total = 100) → **Start Screening** → live progress bar → auto-open results |
| `/screening/:sessionId` | Results (ranking) | Table: Candidate · Resume filename · Skills match · Experience match · Overall score · AI recommendation · HR decision · Action (Review) |
| `/candidates/:id?result=ID` | Candidate Detail | Profile + extracted info + link to original resume · score breakdown · matched skills with evidence · "not evidenced" list · strengths · gaps · AI explanation · **HR decision panel** (Approve / Reject / Needs review, comment, override badge, decision history) · **Send email** button (opens preview modal → "Approve and send") |
| `/emails` | Email Logs | Table: recipient, type, status, time, error |

---

## 12. SECURITY, PRIVACY AND FAIRNESS (all kept in the MVP)

- Secrets only in `backend/.env` (git-ignored). `.env.example` has placeholders. No keys in the frontend.
- File validation (extension + magic bytes + size + count), random stored names, uploads folder not publicly served, resume download by ID only.
- Pydantic validation on all inputs. Safe error messages. Logs contain no resume text or secrets.
- CORS limited to `http://localhost:5173`. Backend runs on localhost.
- Raw resume text is never returned by list endpoints.
- De-identified matching input. No protected attributes or proxies. Permanent score disclaimer.
- Explicit HR confirmation for every email. Honest `sent/failed` status.
- Candidate deletion endpoint.
- **Not claimed production-secure.** Authentication, HTTPS, rate limiting, encryption at rest, and security testing are future work.

---

## 13. DEPENDENCIES AND CREDENTIALS

**Install first (Windows 11):** Python 3.12, Node.js LTS, Git, VS Code. Check: `python --version`, `node --version`, `npm --version`, `git --version`.

**Backend:** `fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `python-dotenv`, `pypdf` (7.2.0), `python-docx`, `langchain`, `langchain-core`, `langchain-groq`, `langgraph`, `sentence-transformers`, `scikit-learn`, `numpy`, `pytest`, `httpx`.

**Frontend:** `react`, `react-dom`, `react-router-dom`, `axios`, `recharts`, `tailwindcss` (+ `postcss`, `autoprefixer`), `vite`, `@vitejs/plugin-react`.

**Credentials:** Groq API key (required, free) · Gmail App Password (optional, only for real email) · a local fake SMTP server (optional, for safe email tests).

**`.env.example` (placeholders only):**
```
APP_ENV=development
GROQ_API_KEY=
LLM_MODEL=                      # set in Step 2.1 after verifying current Groq models
EMBEDDING_MODEL=all-MiniLM-L6-v2
DATABASE_URL=sqlite:///./storage/db/hr_screening.db
UPLOAD_DIR=./storage/uploads
MAX_FILE_SIZE_MB=5
MAX_FILES_PER_UPLOAD=50
CORS_ORIGINS=http://localhost:5173
COMPANY_NAME=Your Company
HR_NAME=HR Team
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=
```

---

## 14. REVISED DEVELOPMENT ROADMAP (24-hour MVP)

Hours are focused working time. The core (Phases 1–4 and 6) is about 21 hours. Phase 5 adds about 2 hours. **This is tight: if you cannot work close to 24 hours, use the cut line early.**

### 14.1 Phases

| Phase | Hours | Goal | Steps | Done when |
|-------|-------|------|-------|-----------|
| **1. Backend foundation** | T+0:00 → 4:30 | Running API, DB, upload, extraction | See Section 16 (exact steps) | Upload/extract/jobs work in `/docs`; Phase 1 tests pass |
| **2. AI core** | T+4:30 → 9:30 | Groq + matching + scoring | 2.1 Verify Groq model, `llm_service` (retry/backoff, missing-key handling) · 2.2 `jd_agent` · 2.3 `resume_agent` · 2.4 `embedding_service` + aliases (20-min time-box) · 2.5 `matching_agent` · 2.6 `scoring_service` | One real JD and 3 resumes produce correct JSON, matches, scores. Scoring tests pass |
| **3. LangGraph + backend completion** | T+9:30 → 12:30 | Whole backend flow | 3.1 `screening_graph.py` · 3.2 `screening_service` + screening endpoints (background task, progress) · 3.3 decision endpoint + candidate detail endpoint · 3.4 dashboard stats · 3.5 delete candidate | Swagger-only run of the entire flow. A bad resume doesn't stop the batch. Missing key gives a clear error |
| **4. Frontend** | T+12:30 → 19:00 | HR dashboard | 4.1 Vite + Tailwind + layout + router + `api.js` · 4.2 `ui.jsx` + Jobs page · 4.3 Screening page (DropZone, progress, weights) · 4.4 Results page · 4.5 Candidate Detail + decision panel · 4.6 Dashboard + chart · 4.7 polish (loading/error/empty states, disclaimer) | Full click-through: job → upload → screen → review → decide |
| **5. SMTP email (if time permits)** | T+19:00 → 21:00 | Safe email | 5.1 `email_service` + preview/send/logs endpoints · 5.2 Send-email modal on Candidate Detail + Email Logs page | Unapproved or undecided candidate is refused. Failure logs `failed`. Success logs `sent` only after SMTP OK |
| **6. Test, README, demo** | T+21:00 → 24:00 | Make it presentable | Run the test checklist · fix bugs · README (Windows setup, run, demo script) · architecture diagram in README · record sample demo flow | Fresh-clone setup works. Demo runs end-to-end |

### 14.2 Checkpoints (go / no-go)
- **T+4:30:** Upload + extraction + jobs working? If not, stop and fix before AI.
- **T+9:30:** Real Groq output matched and scored on 3 resumes? If not, **no new features** until it works.
- **T+12:30:** Whole backend works in Swagger? If not, freeze frontend scope to Jobs, Screening, Results, Candidate Detail.
- **T+19:00:** Click-through works? If not, skip Phase 5 and go straight to Phase 6.

### 14.3 Cut line (drop in this order if behind)
1. Phase 5 email (UI, then backend)
2. Dashboard chart and top-5 list (keep stat cards)
3. `DELETE /api/candidates` endpoint
4. Embeddings (use fallback, Section 10.4)
5. Email Logs page

**Never cut:** bulk upload · extraction · JD input · Groq · matching · explainable scoring/ranking · HR decisions · basic LangGraph · fairness safeguards · disclaimers · error handling.

### 14.4 MVP test checklist (maps to the 16 required tests)

| # | Test | How |
|---|------|-----|
| 1–3 | Upload one PDF / many PDFs / DOCX | Manual (Swagger, then UI) |
| 4 | Reject unsupported type | pytest |
| 5 | Empty/corrupted file | pytest |
| 6 | Extract resume information | pytest (text) + manual (LLM JSON) |
| 7 | Analyze JD | Manual (real Groq) |
| 8 | Compare multiple resumes | Manual |
| 9 | Calculate scores | pytest (fixed inputs, known outputs; weights total 100) |
| 10 | Sort by score | pytest |
| 11 | Store results in DB | pytest + manual |
| 12 | HR approve/reject | pytest + manual |
| 13 | SMTP sending | Manual with a fake local SMTP server, then optional Gmail |
| 14 | Missing/invalid API key | pytest (clear error, no crash) |
| 15 | LLM API failure | pytest with a mocked failing LLM |
| 16 | Partial batch failure | pytest + manual (include one corrupted file) |

---

## 15. FUTURE ENHANCEMENTS (after the MVP, none removed)

| Area | Enhancement |
|------|-------------|
| Workflow | LangGraph `interrupt()` + SQLite checkpointer · `/screening/{id}/finalize` · conditional routing to draft nodes · extra HR-orchestration nodes |
| Email | Draft stage with editing · bulk approve · template editor and `email_templates` table · retry failed emails · Gmail OAuth or a transactional provider |
| UI | Settings page (weights, thresholds, company details, retention) · Screening History page · decision pie chart · advanced filters/export (CSV/PDF) |
| Jobs | Edit/archive/delete job · re-run JD analysis · **JD file upload** |
| Resumes | **OCR** for scanned PDFs · re-parse · cross-job candidate matching |
| AI | Gemini provider switch · configurable thresholds · bias audit reports · multi-language resumes |
| Data | **PostgreSQL** · auto-purge by retention days · encryption at rest |
| Security | **Authentication and roles** · HTTPS · rate limiting · security testing · audit log UI |
| Code | Split `models.py`/`schemas.py` into packages · more tests (integration, frontend) · Docker |
| Docs | `docs/architecture.md`, `database-design.md`, `api-documentation.md`, `project-report.md`, `demo-guide.md` (README covers the essentials in the MVP) |
| Analytics | Advanced analytics and trends |

---

## 16. PHASE 1 EXACT STEPS (T+0:00 → T+4:30)

**Step 1.1: Environment and project skeleton (30 min)**
- Create the folders from Section 6 (`backend`, `frontend` placeholder, `sample_data`, `storage`).
- `git init`, `.gitignore` (venv, `.env`, `storage/`, `node_modules`, `__pycache__`).
- PowerShell in `backend`: create venv with Python 3.12, activate it (`.\venv\Scripts\Activate.ps1`; if blocked, `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`).
- Install only the base packages: FastAPI, uvicorn, python-multipart, pydantic, pydantic-settings, sqlalchemy, python-dotenv, pypdf (7.2.0), python-docx, pytest, httpx. Then `pip freeze > requirements.txt` (saved to `backend/requirements.txt`).
- *Done when:* `python -c "import fastapi, pypdf, docx"` prints no error.

**Step 1.2: Config + app + `/health` (30 min)**
- Files: `.env` (from `.env.example`), `core/config.py`, `main.py`.
- *Done when:* `uvicorn app.main:app --port 8000` runs and `http://localhost:8000/health` and `/docs` open.

**Step 1.3: Database and all 9 models (45 min)**
- Files: `core/database.py` (SQLite, WAL mode, session, create tables on startup), `models.py`.
- *Done when:* the app starts, `storage/db/hr_screening.db` exists, and all 9 tables are listed (check with a 5-line Python check).
- *Optional:* after this step, start `pip install sentence-transformers` (CPU) in a **second terminal** so the slow download runs while you continue.

**Step 1.4: Parsers, utilities, sample data (60 min)**
- Files: `utils.py` (extension + magic-byte check, size check, SHA-256, safe names), `parsers/document_parser.py` (PDF via `pypdf.PdfReader`, DOCX via python-docx, returns text or a typed error: `empty`, `corrupt`, `needs_ocr`), `parsers/regex_extractors.py`.
- Create `sample_data/sample_job_description.txt` and **4 synthetic resumes** (2 DOCX, 2 PDF) plus 3 bad files (empty, corrupted, renamed `.txt`) for tests.
- *Done when:* a quick test prints text from each good file and a correct error for each bad file.

**Step 1.5: Schemas + Jobs API (30 min)**
- Files: `schemas.py` (response envelope, pagination, job schemas), `api/jobs.py`; register router in `main.py`.
- *Done when:* in `/docs` you can POST a job and GET list/one (`jd_analysis_status = pending`).

**Step 1.6: Resume upload API (60 min)**
- Files: `services/resume_service.py`, `api/resumes.py`.
- Behavior: validate each file → hash → duplicate check → save with UUID name → extract text + regex → create candidate (email/phone only) + resume rows → return per-file results. One bad file never fails the batch.
- Includes `GET /api/resumes` and `GET /api/resumes/{id}/file`.
- *Done when:* uploading the 4 good + 3 bad files in `/docs` returns 4 accepted, 3 rejected with reasons; re-uploading shows duplicates.

**Step 1.7: Phase 1 tests (30 min)**
- Files: `tests/conftest.py` (temporary test DB), `tests/test_files_and_parsing.py`, plus the upload cases from `test_api_flow.py`.
- Cover: unsupported type, empty file, corrupt file, duplicate, partial batch failure, PDF/DOCX extraction, regex.
- *Done when:* `pytest` is green.

**Step 1.8: Commit and update tracker (10 min)**
- `git add .`, `git commit -m "Phase 1: backend foundation"`, tick Phase 1 in Section 18, run `pip freeze > requirements.txt`.
- **Checkpoint T+4:30.**

---

## 17. REQUIREMENT TRACEABILITY

| Master-prompt module | MVP | Deferred part |
|----------------------|-----|---------------|
| 1. HR Dashboard | Phase 4 (6 pages, stats, chart) | History and Settings pages, advanced analytics |
| 2. Bulk Upload | Phase 1.6 + 4.3 | none (OCR for scans is under Resume Parsing) |
| 3. Resume Parsing | Phase 1.4 + 2.3 | OCR |
| 4. JD Analysis | Phase 2.2 (manual entry) | JD file upload |
| 5. Matching Engine | Phase 2.4–2.5 | Gemini switch |
| 6. Scoring/Ranking | Phase 2.6 (configurable weights) | Configurable thresholds |
| 7. LangChain | Phase 2.1–2.5 | none |
| 8. LangGraph | Phase 3.1 (basic graph) | `interrupt()`, checkpointer, routing to draft nodes |
| 9. HR Review | Phase 3.3 + 4.5 | none |
| 10. SMTP Email | Phase 5 (preview, confirm, send, log) | Drafts, editing, template editor, OAuth |
| Database (9 entities) | Section 7 | `email_templates`, `app_settings`, PostgreSQL |
| Security/Privacy | Section 12 | Authentication, HTTPS, rate limiting, security testing |
| Testing | Section 14.4 | Extended integration and frontend tests |
| Deliverables 1–20 | README, sample data, FastAPI `/docs`, tests, requirements | Full `docs/` folder |

---

## 18. CODING RULES FOR ALL SESSIONS

1. Follow Sections 5–12 exactly. Ask before changing architecture.
2. Give **complete files** with their paths. Keep code compact and commented where needed.
3. Frontend and backend must match Section 8 exactly.
4. Verify package APIs against installed versions. Do not invent methods.
5. No hardcoded secrets. No fake results in the real flow.
6. Explain each step simply and give Windows PowerShell commands.
7. One step per message. Give a test for each step and wait for the result.
8. Never use or import `fitz` / PyMuPDF. PDF extraction uses `from pypdf import PdfReader`; DOCX extraction uses `python-docx`.

---


## 19. PROGRESS TRACKER

- [x] Phase 0: Architecture and plan (v2, 24-hour MVP)
- [x] Phase 1: Backend foundation (1.1 – 1.8)
- [x] Phase 2: AI core (Groq, JD analysis, resume parsing, matching, scoring and ranking)
- [x] Phase 3: LangGraph + backend completion
  - [x] 3.1 LangGraph screening orchestration
  - [x] 3.2 Screening results API
  - [x] 3.3 HR decision API with override tracking
  - [x] 3.4 Dashboard statistics API
  - [x] 3.5 Candidate soft delete API
  - [x] 3.6 Individual screening result detail API
- [ ] Phase 4: Frontend
- [ ] Phase 5: SMTP email (if time permits)
- [ ] Phase 6: Test, README, demo

**Verified Groq model:** Qwen model configured in the existing backend; verify the exact model ID against current configuration before documenting it.

**Pinned versions:** Python 3.12.10, pypdf 7.2.0, python-docx 1.2.0, pytest 9.2.0, httpx 0.29.0 (backend/requirements.txt).

**Next step:** Phase 4 — Frontend implementation.

**Latest backend verification:** 150 tests passed.
**Latest backend commit:** `3d1c486` — individual screening result detail API.


## 20. ASSUMED DECISIONS (change any that are wrong)

1. Company name and HR name come from `.env` (`COMPANY_NAME`, `HR_NAME`).
2. Groq only in the MVP. Gemini is a future enhancement.
3. Each resume belongs to the job it was uploaded for.
4. Deadline is 24 hours from the start of Step 1.1.