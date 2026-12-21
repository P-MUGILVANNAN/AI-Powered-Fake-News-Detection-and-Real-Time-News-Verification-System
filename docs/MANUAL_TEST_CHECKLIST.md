# VerifiAI – Manual & Responsive UI Test Checklist

Use this checklist after starting MongoDB (`localhost:27017`), seeding the database, training the ISOT models, and launching both Flask (`http://localhost:5000`) and Vite (`http://localhost:5173`).

## 1. User Portal
- [ ] **Registration (`/register`):** Submit invalid email, weak password, mismatched confirm password, then valid user -> redirects to `/login`.
- [ ] **Login (`/login`):** Sign in with registered user -> redirects to `/app/dashboard`.
- [ ] **Dashboard (`/app/dashboard`):** Verify 6 summary cards, 4 Recharts charts, active model card, and recent 5 analyses match MongoDB.
- [ ] **Analyze News (`/app/analyze`):** Submit English headline + article -> verify `Likely Real` (blue badge, never green), `Potentially Fake` (red), or `Uncertain` (amber), plus multi-model comparison and NLP insights.
- [ ] **Non-English Rejection:** Submit non-Latin text -> verify clear `400` error banner.
- [ ] **Verify Claim (`/app/verify`):** Submit a current news headline -> verify Google News RSS / Fact Check results, relevance %, and external links.
- [ ] **History & Bookmarks (`/app/history`, `/app/bookmarks`):** Test search, date range, algorithm filter, pagination, bookmark toggle, PDF download, CSV export, and delete confirmation modal.
- [ ] **Feedback & Notifications (`/app/feedback`, `/app/notifications`):** Submit feedback, verify notification bell badge updates.

## 2. Admin Portal
- [ ] **Admin Login:** Sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD` -> redirects to `/admin/dashboard`.
- [ ] **User Management (`/admin/users`):** Search user, deactivate a test user, confirm test user cannot access `/app/dashboard`, reactivate test user. Confirm last active Admin cannot be deactivated.
- [ ] **Model Management (`/admin/models`):** Activate `naive_bayes` and roll back to `logistic_regression`.
- [ ] **Verification Sources (`/admin/sources`):** Add an `https://` RSS feed, click **Test**, disable/enable, and delete. Verify `http://` or `https://localhost` is rejected.
- [ ] **Audit Logs & System Health (`/admin/audit-logs`, `/admin/system-health`):** Filter audit logs by action; verify MongoDB and Flask health indicators.

## 3. Responsive Viewport Checklist
Test in Chrome DevTools at **360px, 390px, 768px, 1024px, 1440px, and 1920px**:
- [ ] Mobile drawer opens/closes cleanly at `360px` and `390px` with zero horizontal overflow.
- [ ] Desktop sidebar collapses/expands smoothly at `1024px+`.
- [ ] Tables scroll horizontally inside card containers without breaking page width.
- [ ] Charts resize cleanly inside responsive containers.
- [ ] Zero console errors or uncaught network 500s.
