# VerifiAI – Final-Year Viva Questions & Answers (30 Questions)

1. **What is the core problem VerifiAI solves?**  
   It assists users in evaluating news articles by combining supervised NLP fake news classification with on-demand real-time fact-check and RSS evidence retrieval.

2. **Why can't ML classification alone be treated as factual truth?**  
   ML classifiers learn statistical word/n-gram patterns from historical training data; they cannot verify newly emerging real-world facts or distinguish well-written misinformation from genuine reporting with 100% certainty.

3. **Which dataset is used and how is it labeled?**  
   The ISOT Fake News Dataset (`Fake.csv` labeled `0` for Fake and `True.csv` labeled `1` for Real).

4. **How do you prevent data leakage in the ML pipeline?**  
   By splitting data first (70% train, 15% validation, 15% test), removing duplicates/conflicting labels, stripping wire-service markers like `WASHINGTON (Reuters) -`, and fitting `TfidfVectorizer` only on the training split.

5. **Why do you strip `(Reuters)` markers from the ISOT dataset?**  
   In ISOT, almost all `True.csv` articles begin with `CITY (Reuters) -`. Without stripping it, models achieve artificially high accuracy by memorizing the publisher tag instead of learning linguistic patterns.

6. **How does the NLP preprocessing pipeline work?**  
   It decodes/removes HTML, applies NFKC Unicode normalization, lowercases text, removes URLs, tokenizes while keeping numbers/dates, removes stopwords while preserving negation words, lemmatizes tokens, and extracts TF-IDF unigrams and bigrams.

7. **Why is negation preservation important in fake news detection?**  
   Removing words like `not`, `never`, or `no` reverses the meaning of a claim (e.g., "did not approve" becomes "did approve").

8. **Which three ML algorithms are implemented?**  
   Logistic Regression, Multinomial Naive Bayes, and Passive Aggressive Classifier.

9. **Why is probability not displayed for the Passive Aggressive Classifier?**  
   Passive Aggressive is a margin-based linear classifier without native calibrated probabilities; displaying uncalibrated margins as percentages would be misleading.

10. **How is the "best" model selected during training?**  
    By comparing the **Macro F1-score** on the held-out **validation split**, while reserving the test split strictly for final evaluation.

11. **What does the `Uncertain` prediction label mean?**  
    When a probabilistic classifier outputs a probability between `0.40` and `0.60`, VerifiAI flags the result as `Uncertain` and advises reviewing external evidence.

12. **How are trained models stored and loaded?**  
    Complete Scikit-learn pipelines are serialized locally using `Joblib` inside `backend/models/v1/`, tracked in `registry.json` with SHA-256 checksums, and loaded once into memory at Flask startup.

13. **Why are model binaries not stored in MongoDB?**  
    Storing large binary blobs in MongoDB increases database overhead; storing pipelines locally via Joblib and keeping only metadata/checksums in MongoDB is cleaner and faster.

14. **Does core ML prediction work without internet access?**  
    Yes. Once trained, all NLP preprocessing and Joblib inference run 100% locally offline on a standard CPU.

15. **How does real-time news verification work?**  
    It queries the Google Fact Check Tools API (if an API key is set) and approved HTTPS RSS feeds (Google News RSS + Admin-configured RSS sources), deduplicates results, and ranks them by TF-IDF cosine similarity.

16. **How does VerifiAI rank retrieved evidence?**  
    Using TF-IDF vectorization and cosine similarity between the user's query/headline and each retrieved evidence item's title, claim, and summary.

17. **What happens if the Google Fact Check API key is missing or fails?**  
    The system degrades gracefully, continuing RSS news retrieval; if all external providers fail, it returns `Verification Service Unavailable` without crashing the ML prediction.

18. **How is SSRF (Server-Side Request Forgery) prevented?**  
    All verification source URLs must pass `validate_public_https_url()`, which requires `https://` and blocks `localhost`, `.local`, `.internal`, and private/loopback/reserved IP ranges.

19. **How is authentication secured?**  
    Passwords are hashed with PBKDF2-SHA256; JWT access and refresh tokens are issued in HttpOnly cookies with CSRF protection, and logged-out tokens are stored in MongoDB's `revoked_tokens` collection with a TTL index.

20. **How is Role-Based Access Control (RBAC) enforced?**  
    Every protected backend route uses `@auth_required()` or `@auth_required(role="admin")`, which validates the JWT, checks `isActive=True` in MongoDB, and verifies the user's role on the server.

21. **How is the last active Administrator protected?**  
    Before deactivating an Admin account, the backend counts active admins (`count_active_admins()`) and rejects the request if only one active Admin remains.

22. **Why is MongoDB used instead of a relational database?**  
    Analysis records contain nested variable structures (`nlpInsights`, `comparisonResults`, `factCheckResults`, `relatedArticles`), which map naturally to MongoDB's document model.

23. **How are PDF reports generated?**  
    Using ReportLab (`report_service.py`) to build structured multi-section PDFs containing branding, analysis ID, prediction, evidence citations, and Responsible AI disclaimers.

24. **Why does the UI avoid using green for "Likely Real" ML predictions?**  
    To prevent users from mistaking a statistical ML prediction for verified factual truth; green is reserved for verified supporting fact-check evidence and system health indicators.

25. **How are user-submitted feedback items handled?**  
    They are stored in MongoDB with statuses (`Open`, `Under Review`, `Resolved`, `Rejected`) for Admin review and are never used to automatically retrain models.

26. **What is the purpose of `audit_logs`?**  
    To maintain a tamper-evident administrative trail for Admin logins, user activation/deactivation, model activation/rollback, source changes, and record deletions without logging secrets or article text.

27. **How does model version rollback work?**  
    Admins can activate or roll back to any validated local version in `registry.json` via `/api/v1/admin/models/:id/rollback`, updating memory and logging the action.

28. **How are automated tests structured?**  
    Backend tests use `pytest` with `mongomock` and mocked HTTP providers; frontend tests use `vitest` and React Testing Library.

29. **What are the main limitations of the current system?**  
    English-only training corpus (2015–2018 political/world news), no image/video verification, and dependence on internet connectivity for real-time evidence retrieval.

30. **What future enhancements could be added?**  
    Multilingual transformer/TF-IDF models, cross-domain datasets, scheduled RSS caching, and curated human-in-the-loop dataset expansion.
