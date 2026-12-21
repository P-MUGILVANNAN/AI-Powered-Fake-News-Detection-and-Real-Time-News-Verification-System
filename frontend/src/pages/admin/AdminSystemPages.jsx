import React, { useEffect, useState } from 'react';
import { FileDown } from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  LoadingSkeleton,
  PageHeader,
  Pagination,
} from '../../components/ui/Primitives';

export function AdminReportsPage() {
  const { addToast } = useToast();
  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader title="Administrative Reports" subtitle="Export platform-wide statistics" />
      <Card className="p-6 space-y-3">
        <h2 className="font-semibold text-navy">Platform Analysis Summary (CSV)</h2>
        <p className="text-sm text-textSecondary">
          Download all analysis metadata (headlines, predicted labels, algorithms, verification
          statuses, and timestamps) without exposing private article bodies.
        </p>
        <Button
          onClick={async () => {
            try {
              await downloadAuthenticatedFile('/admin/reports/csv', 'verifiai-admin-analyses.csv');
            } catch (err) {
              addToast(getApiErrorMessage(err, 'Failed to export Admin CSV.'), 'error');
            }
          }}
        >
          <FileDown className="w-4 h-4" /> Export Admin CSV
        </Button>
      </Card>
    </div>
  );
}

export function AdminAuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState('');
  const [page, setPage] = useState(1);

  useEffect(() => {
    setLoading(true);
    api
      .get('/admin/audit-logs', {
        params: { page, limit: 20, action: actionFilter || undefined },
      })
      .then((res) => {
        setLogs(res.data?.data || []);
        setPagination(res.data?.pagination || null);
      })
      .finally(() => setLoading(false));
  }, [page, actionFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Activity & Audit Logs"
        subtitle="Security and administrative audit trail"
        actions={
          <select
            value={actionFilter}
            onChange={(e) => {
              setPage(1);
              setActionFilter(e.target.value);
            }}
            className="px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
          >
            <option value="">All Actions</option>
            <option value="ADMIN_LOGIN">Admin Login</option>
            <option value="USER_ACTIVATED">User Activated</option>
            <option value="USER_DEACTIVATED">User Deactivated</option>
            <option value="MODEL_ACTIVATED">Model Activated</option>
            <option value="MODEL_ROLLBACK">Model Rollback</option>
            <option value="SOURCE_CREATED">Source Created</option>
            <option value="SOURCE_UPDATED">Source Updated</option>
            <option value="SOURCE_DELETED">Source Deleted</option>
            <option value="FEEDBACK_STATUS_UPDATED">Feedback Updated</option>
            <option value="SETTINGS_UPDATED">Settings Updated</option>
          </select>
        }
      />
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">Outcome</th>
                  <th className="px-4 py-3">Actor ID</th>
                  <th className="px-4 py-3">Timestamp (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="px-4 py-3 font-medium text-navy">{l.action}</td>
                    <td className="px-4 py-3 text-textSecondary">
                      {l.resourceType} {l.resourceId ? `(${l.resourceId})` : ''}
                    </td>
                    <td className="px-4 py-3">{l.outcome}</td>
                    <td className="px-4 py-3 text-xs text-textSecondary">{l.actorId}</td>
                    <td className="px-4 py-3 text-xs text-textSecondary">
                      {new Date(l.createdAt).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
}

export function AdminSystemHealthPage() {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/admin/health')
      .then((res) => setHealth(res.data?.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSkeleton rows={4} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Health Monitoring"
        subtitle="Flask backend, MongoDB connectivity, ML registry, and verification API status"
      />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-5">
          <div className="text-xs text-textSecondary">FastAPI Backend</div>
          <div className="font-semibold text-success mt-1 uppercase">
            {health?.backendStatus || health?.flaskStatus}
          </div>
        </Card>
        <Card className="p-5">
          <div className="text-xs text-textSecondary">MongoDB Connection</div>
          <div
            className={`font-semibold mt-1 uppercase ${
              health?.database?.connected ? 'text-success' : 'text-danger'
            }`}
          >
            {health?.database?.status}
          </div>
        </Card>
        <Card className="p-5">
          <div className="text-xs text-textSecondary">ML Models Loaded</div>
          <div
            className={`font-semibold mt-1 ${
              health?.modelsAvailable ? 'text-success' : 'text-warning'
            }`}
          >
            {health?.modelsAvailable ? 'Available' : 'Not Trained'}
          </div>
        </Card>
        <Card className="p-5">
          <div className="text-xs text-textSecondary">Fact-Check API Key</div>
          <div className="font-semibold text-navy mt-1">
            {health?.factCheckApiConfigured ? 'Configured' : 'Not Configured (RSS Fallback Active)'}
          </div>
        </Card>
      </div>
      <Card className="p-5 text-sm text-textSecondary">
        Uptime: <strong className="text-navy">{health?.uptimeSeconds}s</strong> • App Version:{' '}
        <strong className="text-navy">{health?.appVersion}</strong>
      </Card>
    </div>
  );
}

export function AdminSettingsPage() {
  const { addToast } = useToast();
  const [settings, setSettings] = useState({
    appName: 'VerifiAI',
    enableRealTimeVerification: true,
    maxEvidenceResults: 8,
  });

  useEffect(() => {
    api.get('/admin/settings').then((res) => {
      if (res.data?.data) setSettings(res.data.data);
    });
  }, []);

  const save = async (e) => {
    e.preventDefault();
    try {
      await api.patch('/admin/settings', settings);
      addToast('System settings updated.', 'success');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to update settings.'), 'error');
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader title="System Settings" subtitle="Configure platform-wide defaults" />
      <Card className="p-6">
        <form onSubmit={save} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Application Name</label>
            <input
              type="text"
              value={settings.appName || ''}
              onChange={(e) => setSettings({ ...settings, appName: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Max Evidence Results</label>
            <input
              type="number"
              min={1}
              max={20}
              value={settings.maxEvidenceResults || 8}
              onChange={(e) =>
                setSettings({ ...settings, maxEvidenceResults: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-sm text-navy">
            <input
              type="checkbox"
              checked={Boolean(settings.enableRealTimeVerification)}
              onChange={(e) =>
                setSettings({ ...settings, enableRealTimeVerification: e.target.checked })
              }
            />
            <span>Enable Real-Time Verification Globally</span>
          </label>
          <div>
            <Button type="submit">Save Settings</Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
