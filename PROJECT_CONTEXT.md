# AI-Powered HR Resume Screening & Recruitment Automation System

## 1. Project Overview

Build an AI-powered recruitment system that helps HR teams screen multiple resumes against a Job Description (JD).

The system should:
- Allow HR to upload multiple PDF and DOCX resumes.
- Accept a Job Description.
- Extract candidate information from resumes.
- Analyze the JD and candidate profiles using an LLM.
- Compare candidates against the job requirements.
- Generate explainable candidate scores.
- Rank candidates based on matching criteria.
- Allow HR to review and approve or reject candidates.
- Send selection or rejection emails only after HR approval.

The AI must assist HR, not make final hiring decisions.

## 2. Approved Technology Stack (Proposed)

| Component | Technology |
|---|---|
| Frontend | React.js + Vite |
| Styling | Tailwind CSS |
| Backend | Python + FastAPI |
| Database | SQLite for MVP |
| PDF Parsing | PyMuPDF |
| DOCX Parsing | python-docx |
| LLM | Groq API |
| LLM Integration | LangChain |
| Workflow Orchestration | LangGraph |
| Matching | Embeddings + Scikit-learn + LLM |
| Email | Python SMTP |
| Configuration | Python dotenv |

Python version: 3.12

Note: Finalize this stack after architecture approval. Do not change it without approval.

## 3. Core Features

1. HR Dashboard
2. Bulk Resume Upload
3. PDF and DOCX Text Extraction
4. Job Description Analysis
5. Candidate Information Extraction
6. Resume-JD Matching
7. Candidate Scoring and Ranking
8. Explainable AI Recommendations
9. HR Review and Approval
10. Email Automation
11. Screening History

## 4. Candidate Scoring

Initial proposed scoring weights:

- Skills Match: 30%
- Experience Match: 25%
- Education Match: 15%
- Responsibilities Match: 20%
- Preferred Skills Match: 10%

Scores must be explainable and configurable. They are matching estimates, not probabilities of job performance.

Do not use protected characteristics in candidate ranking.

## 5. AI Workflow

Proposed workflow:

1. HR uploads resumes.
2. Backend extracts resume text.
3. LLM extracts structured candidate information.
4. LLM analyzes the Job Description.
5. Matching engine compares candidates with the JD.
6. Scoring engine calculates matching scores.
7. Candidates are ranked.
8. HR reviews recommendations.
9. HR approves or rejects candidates.
10. Email system sends messages after approval.

LangGraph may orchestrate these steps.

## 6. Database

Proposed entities:

- Jobs
- Candidates
- Resumes
- ResumeParsedData
- ScreeningResults
- CandidateScores
- HRDecisions
- EmailLogs
- ScreeningSessions

Finalize the schema during architecture design.

## 7. Security and Privacy

- Store API keys in `.env`.
- Never expose secrets in frontend code.
- Never upload secrets to GitHub.
- Validate uploaded files.
- Restrict file types and sizes.
- Protect candidate personal information.
- Require HR approval before sending emails.
- Avoid automated final hiring decisions.

## 8. Development Status

Current Phase: Not Started

### Completed
- Project requirements drafted.
- Initial technology stack proposed.

### Pending
- Architecture approval.
- Folder structure.
- Database design.
- Backend implementation.
- Resume upload and parsing.
- AI matching and scoring.
- Frontend dashboard.
- LangGraph workflow.
- HR approval system.
- Email automation.
- Testing.

## 9. Development Rules

1. Follow the approved architecture.
2. Build one phase at a time.
3. Generate complete working files.
4. Explain where each file belongs.
5. Provide Windows PowerShell commands.
6. Test each phase before proceeding.
7. Do not overwrite working code unnecessarily.
8. Update this document after every completed phase.
9. Record important technical decisions.
10. Do not claim a feature works unless it has been tested.

## 10. Current Next Step

Prepare the complete project architecture and development roadmap.

Wait for HR/project owner approval before starting implementation.