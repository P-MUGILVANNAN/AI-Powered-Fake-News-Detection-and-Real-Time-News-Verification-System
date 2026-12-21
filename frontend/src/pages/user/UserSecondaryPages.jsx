import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { Bell, CheckCheck, FileDown, MessageSquare, User, Settings } from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  PageHeader,
} from '../../components/ui/Primitives';

export function ReportsPage() {
  const { addToast } = useToast();
  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Reports & Export"
        subtitle="Download your personal prediction history CSV, model metrics CSV, or per-analysis PDF reports"
      />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="p-6 space-y-3">
          <h2 className="font-semibold text-navy">Personal History CSV</h2>
          <p className="text-sm text-textSecondary">
            Export all your past news analyses, model probabilities, and verification statuses in
            CSV format.
          </p>
          <Button
            onClick={async () => {
              try {
                await downloadAuthenticatedFile('/reports/history/csv', 'verifiai-my-history.csv');
              } catch (err) {
                addToast(getApiErrorMessage(err, 'Failed to download CSV.'), 'error');
              }
            }}
          >
            <FileDown className="w-4 h-4" /> Download History CSV
          </Button>
        </Card>
        <Card className="p-6 space-y-3">
          <h2 className="font-semibold text-navy">Model Metrics CSV</h2>
          <p className="text-sm text-textSecondary">
            Export validation and test evaluation metrics for all trained ML classifiers.
          </p>
          <Button
            variant="secondary"
            onClick={async () => {
              try {
                await downloadAuthenticatedFile('/reports/models/csv', 'verifiai-model-metrics.csv');
              } catch (err) {
                addToast(getApiErrorMessage(err, 'Model metrics unavailable.'), 'error');
              }
            }}
          >
            <FileDown className="w-4 h-4" /> Export Metrics CSV
          </Button>
        </Card>
        <Card className="p-6 space-y-3">
          <h2 className="font-semibold text-navy">Individual PDF Reports</h2>
          <p className="text-sm text-textSecondary">
            Generate structured ReportLab PDF reports including evidence citations and disclaimers
            from any analysis record.
          </p>
          <Link to="/app/history">
            <Button variant="secondary">Select Analysis in History</Button>
          </Link>
        </Card>
      </div>
    </div>
  );
}

export function FeedbackPage() {
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();
  const [category, setCategory] = useState('Incorrect prediction');
  const [predictionId, setPredictionId] = useState(searchParams.get('predictionId') || '');
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [history, setHistory] = useState([]);

  const loadMyFeedback = async () => {
    try {
      const res = await api.get('/feedback/my');
      setHistory(res.data?.data || []);
    } catch {
      setHistory([]);
    }
  };

  useEffect(() => {
    loadMyFeedback();
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post('/feedback', {
        category,
        predictionId: predictionId.trim() || null,
        message,
      });
      addToast('Feedback submitted. Thank you.', 'success');
      setMessage('');
      loadMyFeedback();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to submit feedback.'), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Submit Feedback"
        subtitle="Report inaccurate predictions, missing evidence, or platform suggestions"
      />
      <Card className="p-6">
        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-navy mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
              >
                <option>Incorrect prediction</option>
                <option>Relevant evidence missing</option>
                <option>Incorrect evidence match</option>
                <option>Technical issue</option>
                <option>General suggestion</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-navy mb-1">
                Analysis ID (Optional)
              </label>
              <input
                type="text"
                value={predictionId}
                onChange={(e) => setPredictionId(e.target.value)}
                placeholder="Paste Analysis ID if applicable"
                className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Message</label>
            <textarea
              rows={4}
              required
              minLength={10}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Describe the issue or suggestion (minimum 10 characters)..."
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <Button type="submit" disabled={submitting}>
            <MessageSquare className="w-4 h-4" />
            {submitting ? 'Submitting...' : 'Submit Feedback'}
          </Button>
        </form>
      </Card>

      <Card className="p-6">
        <h2 className="font-semibold text-navy mb-3">My Submitted Feedback</h2>
        {history.length === 0 ? (
          <p className="text-sm text-textSecondary">No feedback submitted yet.</p>
        ) : (
          <div className="divide-y divide-borderSubtle text-sm">
            {history.map((fb) => (
              <div key={fb.id} className="py-3">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-navy">{fb.category}</span>
                  <span className="px-2 py-0.5 text-xs rounded-full bg-slate-100 text-navy">
                    {fb.status}
                  </span>
                </div>
                <p className="text-textSecondary mt-1">{fb.message}</p>
                {fb.adminResponse && (
                  <p className="text-xs text-primary mt-1">Admin note: {fb.adminResponse}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

export function NotificationsPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get('/notifications');
      setItems(res.data?.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id) => {
    await api.patch(`/notifications/${id}/read`);
    window.dispatchEvent(new Event('verifiai:notifications-updated'));
    load();
  };

  const markAllRead = async () => {
    await api.patch('/notifications/read-all');
    window.dispatchEvent(new Event('verifiai:notifications-updated'));
    addToast('All notifications marked as read.', 'success');
    load();
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Notifications"
        subtitle="System alerts, analysis updates, and feedback status changes"
        actions={
          <Button variant="secondary" size="sm" onClick={markAllRead}>
            <CheckCheck className="w-4 h-4" /> Mark All Read
          </Button>
        }
      />
      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : items.length === 0 ? (
        <EmptyState title="No notifications" description="You are all caught up." />
      ) : (
        <Card className="divide-y divide-borderSubtle">
          {items.map((n) => (
            <div
              key={n.id}
              className={`p-4 flex items-start justify-between gap-4 ${
                n.isRead ? 'bg-white' : 'bg-blue-50/40'
              }`}
            >
              <div className="flex items-start gap-3">
                <Bell className={`w-4 h-4 mt-1 ${n.isRead ? 'text-slate-400' : 'text-primary'}`} />
                <div>
                  <div className="font-medium text-sm text-navy">{n.title}</div>
                  <p className="text-xs text-textSecondary mt-0.5">{n.message}</p>
                  <div className="text-[11px] text-slate-400 mt-1">
                    {new Date(n.createdAt).toLocaleString()}
                  </div>
                </div>
              </div>
              {!n.isRead && (
                <Button size="sm" variant="ghost" onClick={() => markRead(n.id)}>
                  Mark read
                </Button>
              )}
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}

export function ProfilePage() {
  const { user, refreshProfile, logout } = useAuth();
  const { addToast } = useToast();
  const [fullName, setFullName] = useState(user?.fullName || '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');

  const updateProfile = async (e) => {
    e.preventDefault();
    try {
      await api.patch('/auth/profile', { fullName });
      await refreshProfile();
      addToast('Profile updated.', 'success');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Profile update failed.'), 'error');
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    try {
      await api.post('/auth/change-password', { currentPassword, newPassword });
      addToast('Password changed successfully.', 'success');
      setCurrentPassword('');
      setNewPassword('');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Password change failed.'), 'error');
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader title="User Profile" subtitle="Manage your personal information and password" />
      <Card className="p-6">
        <h2 className="font-semibold text-navy mb-4 flex items-center gap-2">
          <User className="w-4 h-4 text-primary" /> Account Information
        </h2>
        <form onSubmit={updateProfile} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Full Name</label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Email</label>
            <input
              type="email"
              disabled
              value={user?.email || ''}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-slate-50 text-textSecondary"
            />
          </div>
          {user?.createdAt && (
            <p className="text-xs text-textSecondary">
              Account Created: {new Date(user.createdAt).toLocaleDateString()}
            </p>
          )}
          <div className="flex items-center gap-3">
            <Button type="submit">Save Profile</Button>
            <Button type="button" variant="secondary" onClick={logout}>
              Logout
            </Button>
          </div>
        </form>
      </Card>

      <Card className="p-6">
        <h2 className="font-semibold text-navy mb-4">Change Password</h2>
        <form onSubmit={changePassword} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Current Password</label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">New Password</label>
            <input
              type="password"
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <Button type="submit" variant="secondary">Update Password</Button>
        </form>
      </Card>
    </div>
  );
}

export function UserSettingsPage() {
  const { user, refreshProfile } = useAuth();
  const { addToast } = useToast();
  const [defaultModel, setDefaultModel] = useState(user?.preferences?.defaultModel || 'best');
  const [defaultAnalysisMode, setDefaultAnalysisMode] = useState(
    user?.preferences?.defaultAnalysisMode || 'simple'
  );
  const [interfaceLanguage, setInterfaceLanguage] = useState(
    user?.preferences?.interfaceLanguage || 'en'
  );
  const [inAppNotifications, setInAppNotifications] = useState(
    user?.preferences?.inAppNotifications ?? true
  );

  const saveSettings = async (e) => {
    e.preventDefault();
    try {
      await api.patch('/auth/profile', {
        preferences: {
          defaultModel,
          defaultAnalysisMode,
          interfaceLanguage,
          inAppNotifications,
        },
      });
      await refreshProfile();
      addToast('Preferences saved.', 'success');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to save preferences.'), 'error');
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader title="Settings" subtitle="Configure default analysis mode, language, and notifications" />
      <Card className="p-6">
        <form onSubmit={saveSettings} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-navy mb-1">
                Default Analysis Mode
              </label>
              <select
                value={defaultAnalysisMode}
                onChange={(e) => setDefaultAnalysisMode(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
              >
                <option value="simple">Simple Mode (Recommended)</option>
                <option value="advanced">Advanced Mode</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-navy mb-1">
                Interface Language
              </label>
              <select
                value={interfaceLanguage}
                onChange={(e) => setInterfaceLanguage(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
              >
                <option value="en">English</option>
                <option value="ta">தமிழ் (Tamil UI Labels Only)</option>
              </select>
              <p className="text-[11px] text-textSecondary mt-1">
                UI translation does not imply Tamil ML news classification support.
              </p>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1 flex items-center gap-2">
              <Settings className="w-4 h-4 text-primary" /> Default ML Classifier (Advanced Mode)
            </label>
            <select
              value={defaultModel}
              onChange={(e) => setDefaultModel(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
            >
              <option value="best">Best Available Model</option>
              <option value="ensemble">Ensemble — Majority Voting</option>
              <option value="logistic_regression">Logistic Regression</option>
              <option value="naive_bayes">Multinomial Naive Bayes</option>
              <option value="passive_aggressive">Passive Aggressive Classifier</option>
            </select>
          </div>
          <label className="inline-flex items-center gap-2 text-sm text-navy cursor-pointer">
            <input
              type="checkbox"
              checked={inAppNotifications}
              onChange={(e) => setInAppNotifications(e.target.checked)}
            />
            <span>Enable in-app notifications</span>
          </label>
          <div>
            <Button type="submit">Save Preferences</Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
