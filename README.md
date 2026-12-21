# VerifiAI – AI News Detection and Verification Platform

**Official Academic Project Title:**  
*AI-Powered Fake News Detection and Real-Time News Verification System Using NLP and Machine Learning*

**Tagline:** Analyze News. Verify Evidence. Make Informed Decisions.

---

## Overview

VerifiAI is a full-stack enterprise-style web application built with **React (Vite + Tailwind CSS)**, **Python FastAPI + Uvicorn**, **MongoDB**, **Scikit-learn / NLTK**, and **ReportLab**. It combines supervised Natural Language Processing (NLP) classification with on-demand external evidence retrieval (Google Fact Check Tools API + reputable news RSS feeds) while maintaining strict separation between statistical ML predictions and factual verification.

## Technology Stack

- **Frontend:** React 18, Vite, Tailwind CSS, React Router DOM, Axios, Recharts, React Hook Form, Lucide React, Vitest, React Testing Library
- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic, PyJWT, SlowAPI, PyMongo, Werkzeug, python-dotenv, OpenAPI 3.0 / Swagger UI
- **Database:** MongoDB (`verifiai_db`)
- **Machine Learning & NLP:** Scikit-learn (TF-IDF unigrams/bigrams, Cosine Similarity, Logistic Regression, Multinomial Naive Bayes, Passive Aggressive / `SGDClassifier`), NLTK, Pandas, NumPy, Joblib
- **Verification & Reporting:** Google Fact Check Tools API, Google News RSS, Feedparser, Requests, ReportLab (PDF), Python CSV

---

## Complete Windows Setup & Run Guide (All Processes)

### Step 1: Start MongoDB
Ensure **MongoDB Community Edition** is running on `localhost:27017` (or set `MONGO_URI` in `backend\.env` for MongoDB Atlas).

In an elevated PowerShell / Command Prompt:
```powershell
net start MongoDB
```

---

### Step 2: Backend Environment Setup
Open **Terminal 1** in `d:\EntryKode\Final_year\ai\backend`:
```powershell
cd d:\EntryKode\Final_year\ai\backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
*(If `.\venv\Scripts\activate` is blocked by PowerShell policy, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or prefix every Python command with `.\venv\Scripts\python.exe`.)*

Edit `backend\.env` and verify:
- `MONGO_URI=mongodb://localhost:27017/`
- `MONGO_DB_NAME=verifiai_db`
- `JWT_SECRET_KEY=<strong-random-32+-char-secret>`
- `ADMIN_EMAIL=<your-admin-email>`
- `ADMIN_PASSWORD=<strong-admin-password>`
- `GOOGLE_FACT_CHECK_API_KEY=` *(optional; RSS verification works without it)*

---

### Step 3: Initialize MongoDB Indexes & Seed Data
With `backend\venv` activated:
```powershell
python -m scripts.create_indexes
python -m scripts.seed_admin
python -m scripts.seed_sources
```

---

### Step 4: Place Dataset & Train ML Models
1. Download the **ISOT Fake News Dataset** (`Fake.csv` and `True.csv`).
2. Place both files inside `d:\EntryKode\Final_year\ai\backend\datasets\`.
3. Run the training and evaluation pipeline:
```powershell
python -m ml.train_model
```
This cleans/deduplicates the corpus, splits 70/15/15, trains all 3 classifiers, evaluates validation & test metrics, and saves Joblib models into `backend\models\v1\`.

---

### Step 5: Start the FastAPI Backend Server
In **Terminal 1** (`backend` with `venv` activated):
```powershell
python app.py
```
*(Or with auto-reload: `uvicorn app:app --host 0.0.0.0 --port 5000 --reload`)*

- **Backend API Base URL:** `http://localhost:5000/api/v1`
- **Swagger UI (API Testing):** `http://localhost:5000/api/v1/docs`
- **ReDoc API Docs:** `http://localhost:5000/api/v1/redoc`

---

### Step 6: Setup & Start the React Frontend
Open **Terminal 2** in `d:\EntryKode\Final_year\ai\frontend`:
```powershell
cd d:\EntryKode\Final_year\ai\frontend
npm install
copy .env.example .env
npm run dev
```
- **Frontend URL:** `http://localhost:5173`

---

## Testing & Production Build

### Backend Tests (Pytest)
```powershell
cd d:\EntryKode\Final_year\ai\backend
.\venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests & Production Build
```powershell
cd d:\EntryKode\Final_year\ai\frontend
npm run test
npm run build
```

---

## API Testing with Swagger UI
1. Start the FastAPI backend (`python app.py`) and open `http://localhost:5000/api/v1/docs`.
2. Test `GET /api/v1/health` and `GET /api/v1/public/model-performance`.
3. Run `POST /api/v1/auth/login` with your user or admin credentials and copy `data.accessToken`.
4. Click **Authorize** (top-right in Swagger UI), paste the token into `bearerAuth`, and test any protected User or Admin endpoint.

---

## Documentation (`docs/`)
- [`docs/PROJECT_DOCUMENTATION.md`](docs/PROJECT_DOCUMENTATION.md) – Complete academic report & Mermaid diagrams
- [`docs/VIVA_QUESTIONS.md`](docs/VIVA_QUESTIONS.md) – 30 project-specific viva Q&As
- [`docs/REQUIREMENT_TRACEABILITY.md`](docs/REQUIREMENT_TRACEABILITY.md) – Requirement traceability matrix
- [`docs/VERIFICATION_REPORT.md`](docs/VERIFICATION_REPORT.md) – Test & verification summary
- [`docs/BUG_FIX_REPORT.md`](docs/BUG_FIX_REPORT.md) – Issues identified and resolved
- [`docs/MANUAL_TEST_CHECKLIST.md`](docs/MANUAL_TEST_CHECKLIST.md) – Manual & responsive UI checklist
- [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) – Phase progress tracker

---

## Troubleshooting
- **`ModuleNotFoundError: No module named 'slowapi'` / `'fastapi'`:** You ran global `python` instead of `venv`. Run `.\venv\Scripts\activate` first or use `.\venv\Scripts\python.exe app.py`.
- **MongoDB Connection Timeout:** Ensure MongoDB service is running (`net start MongoDB`) or update `MONGO_URI` in `backend\.env`.
- **Models Unavailable (`503`):** Place `Fake.csv` and `True.csv` in `backend\datasets\` and run `python -m ml.train_model`.
- **Fact-Check API Unconfigured:** Leave `GOOGLE_FACT_CHECK_API_KEY` blank in `backend\.env`; Google News RSS and approved RSS sources run automatically.
