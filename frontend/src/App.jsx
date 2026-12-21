import React, { Suspense, lazy, useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import ErrorBoundary from './components/common/ErrorBoundary';
import ProtectedRoute from './components/common/ProtectedRoute';
import PublicLayout from './layouts/PublicLayout';
import AppLayout from './layouts/AppLayout';
import { LoadingSkeleton } from './components/ui/Primitives';

// Public pages
import LandingPage from './pages/public/LandingPage';
import {
  AboutPage,
  FaqPage,
  FeaturesPage,
  HowItWorksPage,
  NotFoundPage,
  PrivacyPage,
  PublicModelPerformancePage,
  TermsPage,
  UnauthorizedPage,
} from './pages/public/PublicInfoPages';
import {
  ForgotPasswordPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
} from './pages/public/AuthPages';

// Lazy-loaded User pages
const UserDashboardPage = lazy(() => import('./pages/user/UserDashboardPage'));
const AnalyzeNewsPage = lazy(() => import('./pages/user/AnalyzeNewsPage'));
const VerifyClaimPage = lazy(() => import('./pages/user/VerifyClaimPage'));
const LiveNewsPage = lazy(() => import('./pages/user/LiveNewsPage'));
const HelpCenterPage = lazy(() => import('./pages/user/HelpCenterPage'));
const AnalysisResultPage = lazy(() => import('./pages/user/AnalysisResultPage'));
const HistoryPage = lazy(() => import('./pages/user/HistoryPage'));
const BookmarksPage = lazy(() => import('./pages/user/BookmarksPage'));
const UserModelsPage = lazy(() => import('./pages/user/UserModelsPage'));
import {
  FeedbackPage,
  NotificationsPage,
  ProfilePage,
  ReportsPage,
  UserSettingsPage,
} from './pages/user/UserSecondaryPages';

// Lazy-loaded Admin pages
const AdminDashboardPage = lazy(() => import('./pages/admin/AdminDashboardPage'));
const AdminUsersPage = lazy(() => import('./pages/admin/AdminUsersPage'));
import { AdminAnalysesPage, AdminVerificationsPage } from './pages/admin/AdminAnalysesPage';
import { AdminDatasetsPage, AdminModelsPage } from './pages/admin/AdminModelsDatasetsPage';
import { AdminFeedbackPage, AdminSourcesPage } from './pages/admin/AdminSourcesFeedbackPage';
import {
  AdminAuditLogsPage,
  AdminReportsPage,
  AdminSettingsPage,
  AdminSystemHealthPage,
} from './pages/admin/AdminSystemPages';

function ScrollToTop() {
  const { pathname, hash, key } = useLocation();

  useEffect(() => {
    if ('scrollRestoration' in window.history) {
      window.history.scrollRestoration = 'manual';
    }
  }, []);

  useEffect(() => {
    if (hash) {
      const id = hash.replace('#', '');
      const el = document.getElementById(id);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }
    }
    window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
    const container = document.querySelector('[data-scroll-container="true"]');
    if (container) {
      container.scrollTo({ top: 0, left: 0, behavior: 'auto' });
    }
  }, [pathname, hash, key]);

  return null;
}

function SuspenseFallback() {
  return (
    <div className="p-6">
      <LoadingSkeleton rows={5} />
    </div>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <ScrollToTop />
            <Suspense fallback={<SuspenseFallback />}>
              <Routes>
                {/* Public Routes */}
                <Route element={<PublicLayout />}>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/features" element={<FeaturesPage />} />
                  <Route path="/how-it-works" element={<HowItWorksPage />} />
                  <Route path="/model-performance" element={<PublicModelPerformancePage />} />
                  <Route path="/about" element={<AboutPage />} />
                  <Route path="/faq" element={<FaqPage />} />
                  <Route path="/privacy" element={<PrivacyPage />} />
                  <Route path="/terms" element={<TermsPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/register" element={<RegisterPage />} />
                  <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                  <Route path="/reset-password" element={<ResetPasswordPage />} />
                  <Route path="/unauthorized" element={<UnauthorizedPage />} />
                </Route>

                {/* User Protected Routes */}
                <Route element={<ProtectedRoute />}>
                  <Route path="/app" element={<AppLayout mode="user" />}>
                    <Route index element={<Navigate to="/app/dashboard" replace />} />
                    <Route path="dashboard" element={<UserDashboardPage />} />
                    <Route path="analyze" element={<AnalyzeNewsPage />} />
                    <Route path="verify" element={<VerifyClaimPage />} />
                    <Route path="live-news" element={<LiveNewsPage />} />
                    <Route path="help" element={<HelpCenterPage />} />
                    <Route path="results/:id" element={<AnalysisResultPage />} />
                    <Route path="history" element={<HistoryPage />} />
                    <Route path="bookmarks" element={<BookmarksPage />} />
                    <Route path="models" element={<UserModelsPage />} />
                    <Route path="reports" element={<ReportsPage />} />
                    <Route path="feedback" element={<FeedbackPage />} />
                    <Route path="notifications" element={<NotificationsPage />} />
                    <Route path="profile" element={<ProfilePage />} />
                    <Route path="settings" element={<UserSettingsPage />} />
                  </Route>
                </Route>

                {/* Admin Protected Routes */}
                <Route element={<ProtectedRoute requiredRole="admin" />}>
                  <Route path="/admin" element={<AppLayout mode="admin" />}>
                    <Route index element={<Navigate to="/admin/dashboard" replace />} />
                    <Route path="dashboard" element={<AdminDashboardPage />} />
                    <Route path="users" element={<AdminUsersPage />} />
                    <Route path="analyses" element={<AdminAnalysesPage />} />
                    <Route path="verifications" element={<AdminVerificationsPage />} />
                    <Route path="models" element={<AdminModelsPage />} />
                    <Route path="datasets" element={<AdminDatasetsPage />} />
                    <Route path="sources" element={<AdminSourcesPage />} />
                    <Route path="feedback" element={<AdminFeedbackPage />} />
                    <Route path="reports" element={<AdminReportsPage />} />
                    <Route path="audit-logs" element={<AdminAuditLogsPage />} />
                    <Route path="system-health" element={<AdminSystemHealthPage />} />
                    <Route path="settings" element={<AdminSettingsPage />} />
                  </Route>
                </Route>

                {/* Fallback */}
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </Suspense>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ErrorBoundary>
  );
}
