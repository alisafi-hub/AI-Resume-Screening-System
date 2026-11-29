# AI Resume Screening System
### Intelligent HR Screening and Candidate Evaluation Platform

An AI-powered, web-based HR decision-support system designed to assist recruiters in analyzing job descriptions, processing candidate resumes, evaluating qualifications, and ranking candidates according to job requirements.

**Responsible AI Notice:** AI-generated recommendations are intended to support HR professionals. Final recruitment decisions must always remain with human decision-makers.

---

## 1. Project Overview

The AI Resume Screening System aims to simplify the initial recruitment screening process through artificial intelligence and automated resume analysis.

The platform allows HR professionals to:

- Create and manage job descriptions.
- Upload candidate resumes.
- Extract relevant information from resumes.
- Analyze candidate qualifications against job requirements.
- Generate candidate matching scores.
- Review candidate strengths and potential gaps.
- Rank candidates for further consideration.
- Record HR review decisions.

The system combines Natural Language Processing (NLP), Large Language Models (LLMs), and automated scoring to support candidate evaluation.

## 2. Key Features

### Job Management
- Create and manage job descriptions.
- Analyze job requirements using AI.
- Extract required and preferred skills.

### Resume Processing
- Upload resumes in PDF and DOCX formats.
- Extract relevant candidate information.
- Validate uploaded documents.

### AI-Powered Screening
- Compare candidate profiles with job requirements.
- Generate candidate matching scores.
- Evaluate multiple scoring dimensions.
- Identify matching and missing skills.
- Generate AI-assisted strengths and potential gaps.

### HR Dashboard and Review
- View recruitment and screening information.
- Review candidate scores and rankings.
- Examine candidate evaluation details.
- Record HR review decisions.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js |
| Frontend Build Tool | Vite |
| Backend | Python |
| Backend Framework | FastAPI |
| Database | SQLite |
| AI Provider | Groq API |
| AI Workflow | LangGraph |
| Language Model | Configurable through environment variables |
| Embeddings | Sentence Transformers |
| Data Validation | Pydantic |
| ORM | SQLAlchemy |
| Document Processing | PDF and DOCX |
| Automated Testing | Pytest |
| Version Control | Git and GitHub |

## 4. System Architecture

The application follows a frontend-backend architecture.

```mermaid
flowchart TD
    A[HR User] --> B[React Frontend]
    B --> C[FastAPI Backend]
    C --> D[Job Description Analysis]
    C --> E[Resume Processing]
    D --> F[AI Services]
    E --> F
    F --> G[Candidate Scoring]
    G --> H[SQLite Database]
    H --> I[HR Dashboard and Review]
```

### Architecture Workflow

1. HR users interact with the React frontend.
2. The frontend communicates with the FastAPI backend.
3. The backend processes job descriptions and candidate resumes.
4. AI services analyze candidate information.
5. The scoring service evaluates candidate-job compatibility.
6. Results are stored in the SQLite database.
7. HR professionals review the results through the dashboard.

## 5. Project Requirements

Install the following software:

- Python 3.12
- Node.js 22 or newer
- npm
- Git
- Groq API key for live AI analysis

## 6. Installation and Setup

### Step 1: Clone the Repository

Open PowerShell:

```powershell
git clone https://github.com/alisafi-hub/AI-Resume-Screening-System.git
cd AI-Resume-Screening-System
```

### Step 2: Backend Setup

From the project root:

```powershell
cd backend
py -3.12 -m venv ..\.venv
..\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks virtual environment activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Then activate the environment again.

### Step 3: Environment Configuration

Create the backend environment file:

```powershell
Copy-Item .env.example .env
```

Open `backend\.env` and configure your Groq credentials:

```env
APP_ENV=development
GROQ_API_KEY=your_groq_api_key
LLM_MODEL=your_supported_groq_model
EMBEDDING_MODEL=all-MiniLM-L6-v2
```

The remaining settings, including SQLite database location, upload directory, file limits, and CORS origins, have default values in `.env.example`.

**Important:**
- Never upload your actual `.env` file to GitHub.
- Never share your API key publicly.
- Use a model identifier supported by your Groq account and application.

### Step 4: Run the Backend

From the `backend` directory, with the virtual environment activated:

```powershell
python -m uvicorn app.main:app --reload
```

Backend:

http://127.0.0.1:8000

Interactive API documentation:

http://127.0.0.1:8000/docs

Health check:

http://127.0.0.1:8000/health

### Step 5: Run the Frontend

Open a second PowerShell terminal in the project root:

```powershell
cd frontend
npm ci
npm run dev
```

Open the local frontend address displayed in the terminal. Normally:

http://localhost:5173

## 7. Application Workflow

The typical screening workflow is:

1. Open the HR dashboard.
2. Create a job description.
3. Analyze the job requirements.
4. Upload candidate resumes.
5. Start the screening process.
6. Review candidate scores and rankings.
7. Examine matching skills, strengths, and potential gaps.
8. Record the HR review decision.

## 8. Database and File Storage

The application uses SQLite for local database storage.

Default database configuration:

```env
DATABASE_URL=sqlite:///./storage/db/hr_screening.db
```

Uploaded resumes are stored locally using the configured upload directory:

```env
UPLOAD_DIR=./storage/uploads
```

The upload configuration also supports file-size and upload-count limits.

## 9. Testing

The backend automated tests use Pytest.

From the backend directory, with the virtual environment activated:

```powershell
python -m pytest -q
```

**Previous test result:** 152 backend tests passed during the development verification.

Run the test suite locally to verify your installation and current code.

## 10. Sample Data

The `sample_data` directory contains resume and invalid-document files for development and document-processing tests.

Before distributing or publicly sharing sample files, ensure that they contain no real candidate personal information or confidential data.

## 11. Security and Responsible AI

The system is designed as an academic and local-development HR decision-support application.

Important considerations:

- AI scores are estimates, not predictions of future job performance.
- HR professionals should independently review candidate information.
- Final hiring decisions remain with human recruiters.
- API credentials must remain in local environment files.
- Uploaded resumes may contain sensitive personal information.
- Candidate information should be handled securely and responsibly.

**Production limitations:**

The current application is not production-secure. Authentication, authorization, HTTPS, rate limiting, and a formal security review are not included. Additional security and privacy controls are required before real-world recruitment deployment.

## 12. Future Enhancements

Potential future improvements include:

- User authentication and role-based access control.
- Secure cloud deployment.
- Advanced recruitment analytics.
- Improved candidate management.
- Email notifications and recruitment workflow integration.
- Additional document formats and language support.
- Audit logs and enhanced privacy controls.
- Fairness and bias evaluation mechanisms.

## 13. Repository

**GitHub:**
https://github.com/alisafi-hub/AI-Resume-Screening-System

---

**Project Name:** AI Resume Screening System
**Project Category:** Artificial Intelligence / Human Resource Management
**Application Type:** Web-Based HR Decision-Support System
**Backend:** FastAPI
**Frontend:** React.js
**Database:** SQLite