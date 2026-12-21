# VerifiAI – Project Status Tracker

**Official Title:** AI-Powered Fake News Detection and Real-Time News Verification System Using NLP and Machine Learning  
**Application:** VerifiAI – AI News Detection and Verification Platform  

## Phase Progress
- [x] Workspace & Runtime Inspection (Python 3.13.7, Node v22.18.0, npm 10.9.3)
- [x] Phase 1: Backend Foundation & MongoDB Layer
- [x] Phase 2: Authentication & Security Middleware
- [x] Phase 3: NLP, ML Pipeline & Joblib Registry
- [x] Phase 4: Prediction & Real-Time Verification Engine
- [x] Phase 5: Backend REST API Routes & Reporting
- [x] Phase 6: Frontend Foundation, Public Pages & Auth
- [x] Phase 7: User Dashboard, Analysis, History, Bookmarks, Reports
- [x] Phase 8: Admin CRM, Models, Datasets, Sources, Audit Logs
- [x] Phase 9: Testing (14/14 Pytest, 4/4 Vitest) & Vite Production Build
- [x] Phase 10: Academic Documentation (`docs/`) & `README.md`

## Notes & External Prerequisites
- **MongoDB:** `localhost:27017` timed out during initialization in this environment; start MongoDB Community Edition and run `create_indexes`, `seed_admin`, and `seed_sources` before live execution.
- **ISOT Dataset:** Place `Fake.csv` and `True.csv` in `backend/datasets/` and run `python -m ml.train_model` to generate trained Joblib models and real evaluation metrics.
- **Google Fact Check API:** Optional `GOOGLE_FACT_CHECK_API_KEY` in `backend/.env` (RSS retrieval operates automatically without it).
