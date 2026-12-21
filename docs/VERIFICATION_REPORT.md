# VerifiAI – Final Verification Report

**Project Title:** AI-Powered Fake News Detection and Real-Time News Verification System Using NLP and Machine Learning  
**Application Name:** VerifiAI – AI News Detection and Verification Platform  
**Verification Date:** 2026-12-15  

---

## 1. Environment Details
- **OS:** Windows
- **Python:** 3.13.7 (`backend/venv`)
- **Node.js / npm:** v22.18.0 / 10.9.3
- **MongoDB:** Installed at `C:\Program Files\MongoDB`, **not listening** on `localhost:27017` during this session.

---

## 2. Automated Test Results
- **Backend (`pytest -v`):** **19 passed, 0 failed, 0 skipped** (Duration: `45.83s`)
  - `tests/test_auth.py` (5 passed): registration, duplicate email, invalid password, logout token revocation, admin RBAC, deactivated user blocking.
  - `tests/test_ml_and_predictions.py` (4 passed): NLP negation/HTML cleaning, analyze + compare + bookmark + PDF + CSV + ownership, non-English rejection, missing model `503`.
  - `tests/test_verification_and_admin.py` (5 passed): evidence dedup/ranking/status, unavailable status, SSRF prevention, mocked Fact-Check/RSS verification, last-admin protection & audit logs.
  - `tests/test_workflows_and_security.py` (5 passed): CSV formula injection prevention, model metrics CSV export, feedback-to-notification workflow, model activation/rollback + source CRUD, dashboard & health endpoints.
- **Frontend (`vitest run`):** **6 passed, 0 failed, 0 skipped** (Duration: `11.50s`)
  - UI primitives (`PredictionBadge` no-green rule, `VerificationBadge`, `EmptyState`, `ErrorState`), `LoginPage` form validation, `ProtectedRoute` unauthenticated & non-admin redirects.
- **Frontend Production Build (`vite build`):** **Succeeded** in `14.81s` (`2267 modules transformed`, `dist/index.html` + chunked JS/CSS assets).

---

## 3. Measured Backend Startup & Latency
Measured via `backend/venv/Scripts/python.exe` with `TestConfig` and `mongomock`:
- **Flask App Startup (`create_app`):** `3509.1 ms`
- **Health Endpoint (`GET /api/v1/health`):** `20.0 ms`
- **Registered Flask Routes:** `61`
- **OpenAPI Spec Paths (`/api/v1/openapi.json`):** `19`

---

## 4. Security Findings & Verification
- **Password Hashing:** PBKDF2-SHA256 (`werkzeug.security`), hashes stripped in `serialize_doc()`.
- **JWT & CSRF:** Access (30m) + Refresh (7d) in HttpOnly cookies with CSRF double-submit + Bearer fallback + `revoked_tokens` TTL blocklist.
- **SSRF Protection:** `validate_public_https_url()` blocks HTTP, `localhost`, `.local`, `.internal`, and private/reserved IP ranges.
- **CSV Formula Injection:** Neutralized in `report_service.py` via `_sanitize_csv_cell()`.
- **No Hardcoded Secrets:** Admin seeding uses `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`.

---

## 5. External Blockers (Not Resolvable Without User Environment Setup)
1. **MongoDB Service (`localhost:27017`):** Connection timed out; start MongoDB Community Edition and run `create_indexes`, `seed_admin`, and `seed_sources`.
2. **ISOT Dataset (`Fake.csv`, `True.csv`):** Not present in `backend/datasets/`; place both files there and run `python -m ml.train_model` to generate real evaluation metrics and `backend/models/v1/`.
3. **Google Fact Check API Key & Internet:** `GOOGLE_FACT_CHECK_API_KEY` is blank in `backend/.env`; live external API/RSS calls require internet access (and optional API key for Fact Check API).

---

## 6. Verified Completion Percentages
*(Based strictly on `REQUIREMENT_TRACEABILITY.md`: `PASS / Total * 100`)*

| Area | Passed / Total | Completion % |
|---|---|---|
| **Overall Project** | **20 / 24** | **83.33%** |
| Backend REST APIs & Services | 15 / 15 | 100.00% |
| Authentication & Security | 2 / 2 | 100.00% |
| NLP & ML Pipeline (Code & Unit Tests) | 3 / 4 | 75.00% *(ISOT CSVs blocked)* |
| Real-Time Verification (Logic & Mocks) | 1 / 2 | 50.00% *(Live API/RSS blocked)* |
| Reports & Exports (PDF & CSV) | 1 / 1 | 100.00% |
| User Portal (Pages & Build) | 7 / 7 | 100.00% |
| Admin Portal (Pages & Build) | 6 / 6 | 100.00% |
| MongoDB (Schema & `mongomock`) | 0 / 1 | 0.00% *(Live `27017` blocked)* |
| Documentation (`docs/` & `README.md`) | 1 / 1 | 100.00% |
