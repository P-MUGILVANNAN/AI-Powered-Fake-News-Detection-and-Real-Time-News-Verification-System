import React, { useEffect, useState } from 'react';
import {
  Activity,
  Users,
  SearchCheck,
  ShieldAlert,
  MessageSquare,
  Layers,
  CheckCircle,
  HelpCircle,
} from 'lucide-react';
import api, { getApiErrorMessage } from '../../services/api';
import {
  Card,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  StatCard,
} from '../../components/ui/Primitives';
import {
  SimpleBarChart,
  SimpleLineChart,
  SimplePieChart,
} from '../../components/charts/AnalyticsCharts';

export default function AdminDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/dashboard/admin');
      setData(res.data?.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load admin dashboard.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const s = data?.summary || {};
  const charts = data?.charts || {};
  const activities = data?.recentActivities || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Administrator Dashboard"
        subtitle="Platform-wide analytics, model status, and recent administrative audit activity"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard title="Total Users" value={s.totalUsers ?? 0} icon={Users} />
        <StatCard title="Active Users" value={s.activeUsers ?? 0} icon={CheckCircle} />
        <StatCard title="Total Analyses" value={s.totalAnalyses ?? 0} icon={Activity} />
        <StatCard title="Today's Analyses" value={s.todaysAnalyses ?? 0} icon={SearchCheck} />
        <StatCard title="Likely Real" value={s.likelyReal ?? 0} icon={CheckCircle} />
        <StatCard title="Potentially Fake" value={s.potentiallyFake ?? 0} icon={ShieldAlert} />
        <StatCard title="Uncertain" value={s.uncertain ?? 0} icon={HelpCircle} />
        <StatCard title="Verifications" value={s.verificationRequests ?? 0} icon={SearchCheck} />
        <StatCard title="Open Feedback" value={s.openFeedback ?? 0} icon={MessageSquare} />
        <StatCard title="Model Versions" value={s.availableModelVersions ?? 0} icon={Layers} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Daily Analysis Trend (14 Days)</h2>
          <SimpleLineChart data={charts.dailyAnalysisTrend || []} nameKey="date" />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">User Registration Trend (30 Days)</h2>
          <SimpleLineChart data={charts.userRegistrationTrend || []} nameKey="date" />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Prediction Distribution</h2>
          <SimplePieChart data={charts.predictionDistribution || []} />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Algorithm Usage</h2>
          <SimpleBarChart data={charts.algorithmUsage || []} />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Verification Status Distribution</h2>
          <SimpleBarChart data={charts.verificationDistribution || []} />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Feedback Status Distribution</h2>
          <SimplePieChart data={charts.feedbackStatusDistribution || []} />
        </Card>
      </div>

      <Card className="p-6">
        <h2 className="font-semibold text-navy mb-3">Recent Administrative Activities</h2>
        {activities.length === 0 ? (
          <p className="text-sm text-textSecondary">No recent audit events recorded.</p>
        ) : (
          <div className="divide-y divide-borderSubtle text-sm">
            {activities.map((a) => (
              <div key={a.id} className="py-2.5 flex items-center justify-between gap-4">
                <div>
                  <span className="font-medium text-navy">{a.action}</span>
                  <span className="text-textSecondary ml-2">
                    ({a.resourceType} {a.resourceId ? `#${a.resourceId}` : ''})
                  </span>
                </div>
                <span className="text-xs text-textSecondary">
                  {new Date(a.createdAt).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
