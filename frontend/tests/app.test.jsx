import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import {
  EmptyState,
  ErrorState,
  PredictionBadge,
  VerificationBadge,
} from '../src/components/ui/Primitives';
import { LoginPage } from '../src/pages/public/AuthPages';
import ProtectedRoute from '../src/components/common/ProtectedRoute';
import {
  ModelComparisonCards,
  OverallAssessmentBanner,
} from '../src/components/results/AssessmentComponents';
import { ToastProvider } from '../src/context/ToastContext';

const mockAuthState = {
  user: null,
  isAuthenticated: false,
  isAdmin: false,
  loading: false,
  login: vi.fn(),
};

vi.mock('../src/context/AuthContext', () => ({
  useAuth: () => mockAuthState,
}));

describe('VerifiAI UI Primitives & Auth Validation', () => {
  it('renders PredictionBadge without green styling on Likely Real', () => {
    const { container } = render(<PredictionBadge label="Likely Real" />);
    expect(screen.getByText('Likely Real')).toBeInTheDocument();
    expect(container.firstChild.className).not.toContain('green');
  });

  it('renders VerificationBadge for Supporting Fact-Check Evidence Found', () => {
    render(<VerificationBadge status="Supporting Fact-Check Evidence Found" />);
    expect(screen.getByText('Supporting Fact-Check Evidence Found')).toBeInTheDocument();
  });

  it('renders EmptyState and ErrorState cleanly', () => {
    render(
      <div>
        <EmptyState title="Nothing here" description="No items found" />
        <ErrorState message="Network failed" />
      </div>
    );
    expect(screen.getByText('Nothing here')).toBeInTheDocument();
    expect(screen.getByText('Network failed')).toBeInTheDocument();
  });

  it('validates required fields on LoginPage', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    );
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText('Email is required.')).toBeInTheDocument();
    expect(await screen.findByText('Password is required.')).toBeInTheDocument();
  });

  it('redirects unauthenticated user from ProtectedRoute to /login', () => {
    mockAuthState.isAuthenticated = false;
    mockAuthState.isAdmin = false;
    render(
      <MemoryRouter initialEntries={['/app/dashboard']}>
        <Routes>
          <Route path="/login" element={<div>Login Screen</div>} />
          <Route element={<ProtectedRoute />}>
            <Route path="/app/dashboard" element={<div>Private Dashboard</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );
    expect(screen.getByText('Login Screen')).toBeInTheDocument();
  });

  it('redirects non-admin user from admin ProtectedRoute to /unauthorized', () => {
    mockAuthState.isAuthenticated = true;
    mockAuthState.isAdmin = false;
    render(
      <MemoryRouter initialEntries={['/admin/dashboard']}>
        <Routes>
          <Route path="/unauthorized" element={<div>Unauthorized Screen</div>} />
          <Route element={<ProtectedRoute requiredRole="admin" />}>
            <Route path="/admin/dashboard" element={<div>Admin Panel</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    );
    expect(screen.getByText('Unauthorized Screen')).toBeInTheDocument();
  });

  it('renders OverallAssessmentBanner and ModelComparisonCards without fabricating Passive Aggressive probability', () => {
    const assessment = {
      overallAssessment: 'Likely Fake — Not Independently Verified',
      oneSentenceSummary: 'Our AI flagged this news as potentially fake.',
      aiPredictionStatus: 'Likely Fake',
      evidenceVerificationStatus: 'Related News Found',
      evidenceRelationship: 'Related Information Only',
      plainLanguageExplanation: 'All 3 models classified this as potentially fake.',
      modelAgreement: {
        executedCount: 3,
        fakeCount: 3,
        realCount: 0,
        uncertainCount: 0,
        failedCount: 0,
        status: 'Unanimous Agreement',
        summary: '3 of 3 models',
      },
      warnings: [],
      technicalWarnings: [],
    };
    const data = {
      algorithm: 'logistic_regression',
      modelVersion: 'v1',
      comparisonResults: [
        {
          algorithm: 'logistic_regression',
          predictedLabel: 'Potentially Fake',
          modelProbability: 0.895,
          supportsProbability: true,
          latencyMs: 1.2,
        },
        {
          algorithm: 'passive_aggressive',
          predictedLabel: 'Potentially Fake',
          modelProbability: null,
          decisionMargin: -1.42,
          supportsProbability: false,
          latencyMs: 0.8,
        },
      ],
    };

    render(
      <div>
        <OverallAssessmentBanner assessment={assessment} />
        <ModelComparisonCards data={data} assessment={assessment} />
      </div>
    );
    expect(screen.getByText('Likely Fake — Not Independently Verified')).toBeInTheDocument();
    expect(
      screen.getByText('Probability unavailable — this model uses a linear decision margin.')
    ).toBeInTheDocument();
    expect(screen.getByText('Selected Model')).toBeInTheDocument();
  });
});
