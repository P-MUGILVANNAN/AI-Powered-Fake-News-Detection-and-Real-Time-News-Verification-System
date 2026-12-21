import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Bookmark,
  CheckCircle,
  FileDown,
  HelpCircle,
  SearchCheck,
  ShieldAlert,
  Cpu,
} from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  PredictionBadge,
  StatCard,
  VerificationBadge,
} from '../../components/ui/Primitives';
import {
  SimpleBarChart,
  SimpleLineChart,
  SimplePieChart,
} from '../../components/charts/AnalyticsCharts';

export default function UserDashboardPage() {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/dashboard/user');
      setData(res.data?.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load dashboard.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error} onRetry={loadDashboard} />;

  const s = data?.summary || {};
  const charts = data?.charts || {};
  const recent = data?.recentActivity || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="User Dashboard"
        subtitle="Overview of your news analyses, verification checks, and active ML model"
        actions={
          <>
            <Link to="/app/analyze">
              <Button>
                <SearchCheck className="w-4 h-4" /> Analyze News
              </Button>
            </Link>
            <Link to="/app/verify">
              <Button variant="secondary">
                <ShieldAlert className="w-4 h-4" /> Verify Claim
              </Button>
            </Link>
          </>
        }
      />

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard title="Total Analyses" value={s.totalAnalyses ?? 0} icon={Activity} />
        <StatCard title="Likely Real" value={s.likelyReal ?? 0} icon={CheckCircle} />
        <StatCard title="Potentially Fake" value={s.potentiallyFake ?? 0} icon={ShieldAlert} />
        <StatCard title="Uncertain" value={s.uncertain ?? 0} icon={HelpCircle} />
        <StatCard title="Verifications" value={s.verificationRequests ?? 0} icon={SearchCheck} />
        <StatCard title="Saved" value={s.savedAnalyses ?? 0} icon={Bookmark} />
      </div>

      {/* Model & Quick Info */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="p-5 flex items-center gap-4">
          <Cpu className="w-8 h-8 text-primary shrink-0" />
          <div>
            <div className="text-xs text-textSecondary">Active ML Model</div>
            <div className="font-semibold text-navy">
              {data?.modelInfo
                ? `${data.modelInfo.activeAlgorithm} (${data.modelInfo.version})`
                : 'Not Trained Yet'}
            </div>
          </div>
        </Card>
        <Card className="p-5">
          <div className="text-xs text-textSecondary">Last Analysis Date</div>
          <div className="font-semibold text-navy mt-1">
            {data?.lastAnalysisDate
              ? new Date(data.lastAnalysisDate).toLocaleString()
              : 'No analyses yet'}
          </div>
        </Card>
        <Card className="p-5 flex items-center justify-between">
          <div>
            <div className="text-xs text-textSecondary">Export History</div>
            <div className="font-semibold text-navy mt-1">CSV & PDF Reports</div>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={async () => {
              try {
                await downloadAuthenticatedFile('/reports/history/csv', 'verifiai-my-history.csv');
              } catch (err) {
                addToast(getApiErrorMessage(err, 'Failed to download CSV.'), 'error');
              }
            }}
          >
            <FileDown className="w-4 h-4" /> CSV
          </Button>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Prediction Distribution</h2>
          <SimplePieChart data={charts.predictionDistribution || []} />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Verification Status Distribution</h2>
          <SimpleBarChart data={charts.verificationDistribution || []} />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Daily Analysis Activity (14 Days)</h2>
          <SimpleLineChart data={charts.dailyActivity || []} nameKey="date" />
        </Card>
        <Card className="p-5">
          <h2 className="font-semibold text-navy mb-3">Monthly Analysis Trend</h2>
          <SimpleBarChart data={charts.monthlyTrend || []} nameKey="month" />
        </Card>
      </div>

      {/* Recent Activity */}
      <Card className="overflow-hidden">
        <div className="px-5 py-4 border-b border-borderSubtle flex items-center justify-between">
          <h2 className="font-semibold text-navy">Recent Analyses</h2>
          <Link to="/app/history" className="text-xs font-medium text-primary hover:underline">
            View All History →
          </Link>
        </div>
        {recent.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No analyses yet"
              description="Submit your first news headline or article to view ML classification and evidence results."
              action={
                <Link to="/app/analyze">
                  <Button size="sm">Analyze News</Button>
                </Link>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-5 py-3">Headline</th>
                  <th className="px-5 py-3">Prediction</th>
                  <th className="px-5 py-3">Verification</th>
                  <th className="px-5 py-3">Date</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {recent.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/60">
                    <td className="px-5 py-3 font-medium text-navy max-w-xs truncate">
                      {item.headline}
                    </td>
                    <td className="px-5 py-3">
                      <PredictionBadge label={item.predictedLabel} />
                    </td>
                    <td className="px-5 py-3">
                      <VerificationBadge status={item.verificationStatus} />
                    </td>
                    <td className="px-5 py-3 text-textSecondary">
                      {new Date(item.createdAt).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <Link
                        to={`/app/results/${item.id}`}
                        className="text-primary font-medium hover:underline"
                      >
                        View
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
