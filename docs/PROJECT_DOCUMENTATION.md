# VerifiAI – Final-Year Engineering Project Documentation

**Project Title:** AI-Powered Fake News Detection and Real-Time News Verification System Using NLP and Machine Learning  
**Application Name:** VerifiAI – AI News Detection and Verification Platform  
**Tagline:** Analyze News. Verify Evidence. Make Informed Decisions.

---

## 1. Abstract
VerifiAI is an integrated full-stack web application that addresses the spread of digital misinformation by combining supervised Natural Language Processing (NLP) classification with on-demand real-time evidence retrieval. Using TF-IDF vectorization and three supervised classifiers (Logistic Regression, Multinomial Naive Bayes, and Passive Aggressive Classifier) trained on the ISOT Fake News Dataset, the system evaluates linguistic patterns locally and offline. When internet connectivity is available, VerifiAI queries the Google Fact Check Tools API and approved HTTPS RSS feeds, ranks retrieved evidence using cosine similarity, and presents transparent reports without conflating statistical predictions with factual truth.

## 2. Introduction
Digital news spreads rapidly across social media and online portals, often outpacing manual verification. Automated text classifiers can flag stylistic indicators of fabricated content, but they cannot independently verify breaking events. VerifiAI bridges this gap by pairing explainable ML classification with live evidence aggregation, role-based access control, PDF/CSV reporting, and administrative governance.

## 3. Problem Statement
1. Manual fact-checking is slow and cannot scale to high-volume news consumption.
2. Standalone ML classifiers suffer from domain shift and cannot verify newly emerging facts.
3. Many existing academic prototypes lack authentication, auditability, graceful external failure handling, and clear disclaimers distinguishing ML probability from factual proof.

## 4. Existing System
Existing tools typically fall into two disconnected categories:
- **Pure ML notebooks/scripts:** Lack web interfaces, user history, evidence retrieval, and security controls.
- **Manual fact-checking portals:** Provide authoritative reviews but require manual searching across multiple websites.

## 5. Proposed System
VerifiAI unifies both approaches in a modular Flask + React + MongoDB architecture:
- Reproducible NLP preprocessing shared identically across training and inference.
- Multi-algorithm comparison with explicit uncertainty handling (`40%–60%` probability band).
- On-demand external verification via Google Fact Check Tools API and reputable RSS feeds with SSRF protection.
- Complete User and Admin workspaces with ReportLab PDF exports, CSV exports, feedback, notifications, and audit logging.

## 6. Project Objectives
1. Detect potentially fake news patterns using three trained ML classifiers.
2. Preprocess news text with HTML cleaning, negation preservation, lemmatization, and TF-IDF.
3. Compare multiple algorithms and report genuine evaluation metrics.
4. Retrieve, deduplicate, and rank real-time fact-check and news RSS evidence.
5. Maintain user analysis history, bookmarks, feedback, and notifications.
6. Provide Admin governance for users, models, datasets, RSS sources, and system health.

## 7. Project Scope
- **In Scope:** English-language news headline/article classification, offline ML prediction after training, on-demand fact-check/RSS verification, PDF/CSV reporting, and Admin CRM.
- **Out of Scope:** Non-English languages, image/video deepfake detection, continuous global web crawling, and automated retraining from unverified user feedback.

## 8. Functional Requirements
- **Guest:** View landing page, features, workflow, public model metrics, and register/login.
- **Registered User:** Analyze news, compare algorithms, verify claims, view history, bookmark analyses, download PDF/CSV reports, submit feedback, manage profile/notifications.
- **Administrator:** Manage users (activate/deactivate), monitor analyses/verifications, activate/rollback model versions, manage HTTPS RSS sources, review feedback, inspect audit logs and system health.

## 9. Non-Functional Requirements
- **Security:** PBKDF2-SHA256 password hashing, JWT + HttpOnly cookies + CSRF protection, token revocation, RBAC, rate limiting, SSRF prevention, and secure HTTP headers.
- **Performance:** Models loaded once at startup, HTTP session reuse, MongoDB indexes, pagination, and 5-minute verification query caching.
- **Reliability:** Graceful degradation when MongoDB, Fact-Check API, or RSS feeds are unavailable.

## 10. Hardware Requirements
- Standard Windows/Linux laptop or desktop (x64 CPU, 8 GB RAM recommended, no GPU required).
- At least 2 GB free disk space for Python virtual environment, Node modules, ISOT dataset, and Joblib artifacts.

## 11. Software Requirements
- **OS:** Windows 10/11
- **Backend:** Python 3.11+ (verified on Python 3.13.7), Flask 3.x, Scikit-learn, NLTK, Pandas, NumPy, Joblib, ReportLab, PyMongo, Feedparser
- **Frontend:** Node.js 18+ (verified on v22.18.0), React 18, Vite, Tailwind CSS, Recharts, Axios, React Hook Form
- **Database:** MongoDB Community Edition (or MongoDB Atlas Free Tier)

## 12. System Architecture

```mermaid
flowchart LR
    User["User / Admin Browser (React + Vite)"] -->|REST API / JWT Cookies| API["Flask Monolith (/api/v1)"]
    API --> Auth["Auth & RBAC Middleware"]
    API --> Pred["Prediction Service"]
    API --> Verif["Verification Service"]
    API --> Rep["ReportLab PDF & CSV"]
    Pred --> ML["Joblib Model Registry (LR, NB, PA)"]
    Verif --> FC["Google Fact Check API"]
    Verif --> RSS["Approved HTTPS RSS Feeds"]
    API --> DB[("MongoDB: verifiai_db")]
```

## 13. Module Descriptions
1. **Public Website:** Landing, Features, How It Works, Model Performance, About, Privacy, Terms.
2. **Authentication:** Registration, Login, Refresh, Logout with `revoked_tokens`, Profile, Password Change.
3. **NLP & ML Engine:** `preprocess.py`, `dataset_loader.py`, `train_model.py`, `evaluate_model.py`, `model_registry.py`.
4. **Verification Engine:** `verification_service.py` + `evidence_service.py` for API/RSS retrieval and cosine ranking.
5. **User Workspace:** Dashboard, Analyze, Verify, Result, History, Bookmarks, Models, Reports, Feedback, Notifications, Profile, Settings.
6. **Admin CRM:** Overview, Users, Analyses, Verifications, Models, Datasets, Sources, Feedback, Reports, Audit Logs, Health, Settings.

## 14. Use Case Diagram

```mermaid
flowchart TD
    Guest((Guest)) --> UC1["View Landing & Public Metrics"]
    Guest --> UC2["Register / Login"]
    User((Registered User)) --> UC3["Analyze News & Compare Models"]
    User --> UC4["Verify Claim via Fact-Check & RSS"]
    User --> UC5["View History, Bookmarks & PDF/CSV"]
    User --> UC6["Submit Feedback"]
    Admin((Administrator)) --> UC7["Manage Users & Roles"]
    Admin --> UC8["Activate / Rollback ML Models"]
    Admin --> UC9["Manage Approved RSS Sources"]
    Admin --> UC10["Inspect Audit Logs & System Health"]
```

## 15. Data Flow Diagram — Level 0

```mermaid
flowchart LR
    U[User / Admin] -->|News Text, Claims, Credentials| S((VerifiAI System))
    S -->|Predictions, Evidence, PDF/CSV Reports| U
    S <-->|Fact-Check & RSS Queries| E[External News & Fact-Check APIs]
    S <-->|Read / Write Records| D[(MongoDB)]
```

## 16. Data Flow Diagram — Level 1

```mermaid
flowchart TD
    U[User] -->|1. Submit Article| P1[Input & Language Validation]
    P1 -->|2. Raw Text| P2[NLP Preprocessing & TF-IDF]
    P2 -->|3. Feature Vector| P3[ML Classifier Inference]
    P1 -->|4. Query| P4[Real-Time Verification Engine]
    P3 -->|5. Label & Probability| P5[Result Aggregator & MongoDB]
    P4 -->|6. Ranked Evidence| P5
    P5 -->|7. JSON / PDF Report| U
```

## 17. Activity Diagram

```mermaid
stateDiagram-v2
    [*] --> SubmitArticle
    SubmitArticle --> ValidateInput
    ValidateInput --> ReturnError: Invalid or Non-English
    ValidateInput --> PreprocessNLP: Valid English Text
    PreprocessNLP --> RunMLClassifier
    RunMLClassifier --> CheckVerificationFlag
    CheckVerificationFlag --> RetrieveEvidence: Enabled
    CheckVerificationFlag --> SaveResult: Disabled
    RetrieveEvidence --> RankEvidence
    RankEvidence --> SaveResult
    SaveResult --> DisplayResult
    DisplayResult --> [*]
```

## 18. Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant React as React Frontend
    participant Flask as Flask API
    participant ML as Joblib Pipeline
    participant Ext as Fact-Check / RSS
    participant DB as MongoDB

    User->>React: Submit news & click Analyze
    React->>Flask: POST /api/v1/predictions/analyze
    Flask->>Flask: Validate JWT, English text, NLP preprocess
    Flask->>ML: predict() & predict_proba()
    ML-->>Flask: Label & probability
    opt Real-Time Verification Enabled
        Flask->>Ext: Query Fact Check API & RSS
        Ext-->>Flask: Claims & articles
        Flask->>Flask: Deduplicate & TF-IDF cosine rank
    end
    Flask->>DB: Insert prediction, verification, notification
    DB-->>Flask: Saved IDs
    Flask-->>React: 201 Created (Result JSON)
    React-->>User: Render Analysis Result Page
```

## 19. Class Diagram (Backend Core Services)

```mermaid
classDiagram
    class ModelRegistryManager {
        +registry: dict
        +loaded_models: dict
        +load_registry()
        +get_pipeline(algorithm, version)
        +activate_version(version, algorithm)
        +get_metrics_summary()
    }
    class PredictionService {
        +analyze_news_article(user_id, registry, payload)
        +compare_only(registry, payload)
    }
    class VerificationService {
        +run_verification(user_id, headline, claim, article_text)
        +fetch_google_fact_checks(query, api_key)
        +fetch_rss_evidence(query)
    }
    class EvidenceService {
        +deduplicate_evidence(items)
        +rank_evidence_by_relevance(query_text, items)
        +determine_verification_status(fact_checks, articles, any_ok)
    }
    PredictionService --> ModelRegistryManager
    PredictionService --> VerificationService
    VerificationService --> EvidenceService
```

## 20. MongoDB Database Schema (`verifiai_db`)
Collections implemented in `backend/database.py`:
1. `users` (`_id`, `fullName`, `email` [unique], `passwordHash`, `role`, `isActive`, `preferences`, `createdAt`, `updatedAt`, `lastLoginAt`)
2. `predictions` (`_id`, `userId`, `headline`, `articleText`, `sourceUrl`, `sourceName`, `publicationDate`, `predictedLabel`, `modelProbability`, `algorithm`, `modelVersion`, `processingTimeMs`, `nlpInsights`, `comparisonResults`, `verificationStatus`, `verificationId`, `createdAt`)
3. `verifications` (`_id`, `userId`, `predictionId`, `claim`, `query`, `status`, `factCheckResults`, `relatedArticles`, `providerStatus`, `checkedAt`)
4. `bookmarks` (`_id`, `userId`, `predictionId` [unique compound index], `createdAt`)
5. `model_registry` (`_id`, `modelName`, `algorithm`, `version`, `datasetVersion`, `metrics`, `artifactReference`, `checksum`, `isActive`, `trainedAt`, `activatedAt`)
6. `dataset_metadata` (`_id`, `name`, `version`, `source`, `license`, `checksum`, `totalRecords`, `classDistribution`, `splitInformation`, `createdAt`)
7. `verification_sources` (`_id`, `name`, `sourceType`, `websiteUrl`, `feedUrl`, `description`, `isActive`, `lastCheckedAt`, `lastStatus`, `createdAt`, `updatedAt`)
8. `feedback` (`_id`, `userId`, `predictionId`, `category`, `message`, `status`, `adminResponse`, `createdAt`, `updatedAt`)
9. `notifications` (`_id`, `userId`, `type`, `title`, `message`, `isRead`, `createdAt`, `readAt`)
10. `audit_logs` (`_id`, `actorId`, `action`, `resourceType`, `resourceId`, `outcome`, `metadata`, `createdAt`)
11. `system_settings` (`_id`, `key` [unique], `value`, `updatedBy`, `updatedAt`)
12. `revoked_tokens` (`_id`, `tokenId` [unique], `expiresAt` [TTL index], `createdAt`)

## 21. Dataset Description
- **Dataset:** ISOT Fake News Dataset (`Fake.csv` = label `0`, `True.csv` = label `1`).
- **Columns:** `title`, `text`, `subject`, `date`.
- **Preparation (`dataset_loader.py`):** Strips wire markers (e.g., `WASHINGTON (Reuters) -`), removes missing/short entries, drops conflicting labels, deduplicates processed text, and performs a stratified 70% train / 15% validation / 15% test split (`random_state=42`).
- **Limitations:** Primarily US political/world news from 2015–2018 in English.

## 22. NLP Methodology
Implemented in `backend/ml/preprocess.py`:
1. HTML entity unescaping and tag stripping.
2. NFKC Unicode normalization and lowercase conversion.
3. URL removal and whitespace normalization.
4. Alphanumeric tokenization preserving numbers, dates, and contractions.
5. Stop-word removal while **preserving negation words** (`not`, `no`, `never`, `cannot`, etc.).
6. WordNet lemmatization.
7. TF-IDF vectorization (`ngram_range=(1, 2)`, `max_features=25000`, `sublinear_tf=True`, `min_df=2`).

## 23. Machine Learning Algorithms
1. **Logistic Regression (`C=1.5`, `max_iter=1000`):** Strong linear baseline providing calibrated probabilities and interpretable feature coefficients.
2. **Multinomial Naive Bayes (`alpha=0.5`):** Fast probabilistic generative classifier well-suited for word-count/TF-IDF text features.
3. **Passive Aggressive Classifier (`C=0.5` / `SGDClassifier` PA-I):** Margin-based online linear classifier; probability is intentionally omitted (`null`) since uncalibrated margins are not probabilities.

## 24. Training Workflow
1. Place `Fake.csv` and `True.csv` in `backend/datasets/`.
2. Run `python -m ml.train_model`.
3. Pipelines are fitted exclusively on `X_train` (preventing data leakage), selected by `validation.macroF1Score`, evaluated on `X_test`, and saved to `backend/models/v1/` with SHA-256 checksums.

## 25–26. Model Evaluation & Confusion Matrix
`evaluate_model.py` computes Accuracy, Precision, Recall, F1-score, Macro F1-score, ROC-AUC, per-class Fake/Real metrics, average prediction latency (ms), and the 2×2 Confusion Matrix for both validation and test splits. Genuine metrics are populated in `backend/models/v1/metrics.json` upon running `python -m ml.train_model` with the ISOT dataset.

## 27. Real-Time Verification Methodology
1. Build concise query from headline/claim/leading words.
2. Query Google Fact Check Tools API (if key configured) and approved HTTPS RSS feeds (Google News RSS + MongoDB `verification_sources`).
3. Deduplicate by URL and normalized headline.
4. Rank using TF-IDF cosine similarity against the user's query.
5. Assign transparent status (`Supporting Fact-Check Evidence Found`, `Contradictory Fact-Check Evidence Found`, `Conflicting Fact-Check Evidence`, `Related News Found`, `Insufficient Evidence`, or `Verification Service Unavailable`).

## 28. API Documentation
Base URL: `/api/v1` — Interactive Swagger UI available at `/api/v1/docs` and OpenAPI 3.0 JSON at `/api/v1/openapi.json`.

## 29. Security Implementation
- PBKDF2-SHA256 password hashing via Werkzeug.
- JWT access (30m) and refresh (7d) tokens in HttpOnly cookies with CSRF double-submit protection and `revoked_tokens` TTL blocklist.
- Rate limiting via Flask-Limiter.
- SSRF prevention (`validate_public_https_url`) blocking HTTP, localhost, `.local`, and private/reserved IPs on RSS sources.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`).

## 30–31. Testing Methodology & Results
- **Backend:** Pytest suite in `backend/tests/` covering Auth/RBAC, NLP/ML pipeline, prediction/comparison, PDF/CSV generation, SSRF, verification statuses, and Admin governance using `mongomock` and mocked external HTTP providers.
- **Frontend:** Vitest + React Testing Library in `frontend/tests/` covering UI primitives, responsible color badges, and Login form validation, plus Vite production build verification.

## 32. Screenshots Checklist
1. Public Landing Page & Model Performance Page
2. User Login & Registration
3. User Dashboard (Summary Cards + 4 Recharts)
4. Analyze News Form & Analysis Result Page (Predictions + Comparison + Evidence + NLP Insights)
5. Prediction History & Saved Bookmarks
6. Downloaded ReportLab PDF Report
7. Admin Dashboard, User Management, Model Versions, Verification Sources, Audit Logs, and System Health

## 33–36. Advantages, Limitations, Future Enhancements & Conclusion
- **Advantages:** Free/open-source stack, offline core ML, transparent uncertainty & disclaimers, live evidence cross-checking, enterprise RBAC and auditability.
- **Limitations:** Trained on 2015–2018 English political news; real-time verification depends on internet access and optional API key.
- **Future Enhancements:** Multi-language support, temporal cross-dataset evaluation, and curated human-reviewed retraining workflows.
- **Conclusion:** VerifiAI demonstrates a complete, secure, and responsible engineering implementation of NLP fake news detection paired with real-time evidence verification.

## 37. References
1. Ahmed, H., Traore, I., & Saad, S. (2018). *Detecting opinion spams and fake news using text classification*. Security and Privacy, 1(1), e9. (ISOT Dataset)
2. Scikit-learn Documentation: *Working With Text Data & TF-IDF*.
3. NLTK Documentation: *Natural Language Toolkit*.
4. Google Fact Check Tools API Documentation.
5. Flask, Flask-JWT-Extended, PyMongo, ReportLab, and React Official Documentation.

## 38–40. Installation, User & Admin Manuals
See `README.md` for complete Windows installation, database initialization, dataset placement, model training, and startup commands.
