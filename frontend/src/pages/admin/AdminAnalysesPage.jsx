import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, FileDown, Trash2 } from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  ConfirmDialog,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  Pagination,
  PredictionBadge,
  VerificationBadge,
} from '../../components/ui/Primitives';

export function AdminAnalysesPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [prediction, setPrediction] = useState('');
  const [page, setPage] = useState(1);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const load = async (targetPage = page) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/admin/predictions', {
        params: {
          page: targetPage,
          limit: 15,
          search: search.trim() || undefined,
          prediction: prediction || undefined,
        },
      });
      setItems(res.data?.data || []);
      setPagination(res.data?.pagination || null);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load analyses.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => load(page), 250);
    return () => clearTimeout(t);
  }, [search, prediction, page]);

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.delete(`/admin/predictions/${deleteTarget.id}`);
      addToast('Record deleted and audited.', 'success');
      setDeleteTarget(null);
      load(page);
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Delete failed.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Analysis Records Management"
        subtitle="Monitor platform-wide predictions without unnecessarily exposing private article bodies"
        actions={
          <Button
            variant="secondary"
            size="sm"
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
        }
      />

      <Card className="p-4 flex flex-wrap gap-3">
        <input
          type="search"
          placeholder="Search headline..."
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm flex-1 min-w-[200px]"
        />
        <select
          value={prediction}
          onChange={(e) => {
            setPage(1);
            setPrediction(e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
        >
          <option value="">All Predictions</option>
          <option value="Likely Real">Likely Real</option>
          <option value="Potentially Fake">Potentially Fake</option>
          <option value="Uncertain">Uncertain</option>
        </select>
      </Card>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => load(page)} />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-4 py-3">Headline</th>
                  <th className="px-4 py-3">Prediction</th>
                  <th className="px-4 py-3">Algorithm</th>
                  <th className="px-4 py-3">Verification</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3 font-medium text-navy max-w-xs truncate">
                      {item.headline}
                    </td>
                    <td className="px-4 py-3">
                      <PredictionBadge label={item.predictedLabel} />
                    </td>
                    <td className="px-4 py-3 text-textSecondary">{item.algorithm}</td>
                    <td className="px-4 py-3">
                      <VerificationBadge status={item.verificationStatus} />
                    </td>
                    <td className="px-4 py-3 text-textSecondary">
                      {new Date(item.createdAt).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-right space-x-1">
                      <Link
                        to={`/app/results/${item.id}`}
                        title="View Details"
                        className="inline-flex p-1.5 rounded hover:bg-slate-100 text-primary align-middle"
                      >
                        <Eye className="w-4 h-4" />
                      </Link>
                      <Button size="sm" variant="ghost" onClick={() => setDeleteTarget(item)}>
                        <Trash2 className="w-4 h-4 text-danger" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </Card>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove Analysis Record"
        message="This administrative deletion will be recorded in the audit log."
        confirmLabel="Remove"
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}

export function AdminVerificationsPage() {
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  useEffect(() => {
    setLoading(true);
    api
      .get('/admin/verifications', { params: { page, limit: 15 } })
      .then((res) => {
        setItems(res.data?.data || []);
        setPagination(res.data?.pagination || null);
      })
      .finally(() => setLoading(false));
  }, [page]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Verification Requests Monitor"
        subtitle="Track real-time evidence retrieval outcomes and provider availability"
      />
      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-4 py-3">Claim / Query</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Fact-Checks</th>
                  <th className="px-4 py-3">RSS Articles</th>
                  <th className="px-4 py-3">Checked At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {items.map((v) => (
                  <tr key={v.id}>
                    <td className="px-4 py-3 font-medium text-navy max-w-xs truncate">{v.query}</td>
                    <td className="px-4 py-3">
                      <VerificationBadge status={v.status} />
                    </td>
                    <td className="px-4 py-3">{(v.factCheckResults || []).length}</td>
                    <td className="px-4 py-3">{(v.relatedArticles || []).length}</td>
                    <td className="px-4 py-3 text-textSecondary">
                      {new Date(v.checkedAt).toLocaleString()}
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
