# AI Resume Screening System

A local HR decision-support application with a FastAPI backend and React/Vite frontend. AI recommendations are advisory; final hiring decisions remain with HR.

## Requirements

- Python 3.12
- Node.js 22 or newer
- A Groq API key for live JD/resume analysis

## Backend setup (PowerShell)

```powershell
cd backend
py -3.12 -m venv ..\.venv
..\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env` and set `GROQ_API_KEY` and `LLM_MODEL`. Do not share or commit this file.

Start the API:

```powershell
python -m uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs
Health check: http://localhost:8000/health

## Frontend setup (second PowerShell terminal)

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal (normally http://localhost:5173).

## Tests

From the backend folder with the virtual environment active:

```powershell
python -m pytest -q
```

The `sample_data` folder contains synthetic resumes and invalid files used only by automated tests. Do not use them as real candidate records.

## Configuration and safety

- Copy `backend/.env.example` to `backend/.env` and provide local credentials there.
- The SQLite database and uploaded resumes are stored under the backend storage directory by default.
- The app is intended for local development and is not production-secure. Authentication, authorization, HTTPS, rate limiting, and a formal security review are not included.
- Screening scores are decision-support estimates, not predictions of job performance.
