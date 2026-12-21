import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, Eye, FileDown, Trash2 } from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  Pagination,
  PredictionBadge,
  VerificationBadge,
} from '../../components/ui/Primitives';

export default function HistoryPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const [prediction, setPrediction] = useState('');
  const [verificationStatus, setVerificationStatus] = useState('');
  const [algorithm, setAlgorithm] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sortOrder, setSortOrder] = useState('desc');
  const [page, setPage] = useState(1);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadHistory = async (targetPage = page) => {
    setLoading(true);
    setError('');
    try {
      const params = { page: targetPage, limit: 10 };
      if (search.trim()) params.search = search.trim();
      if (prediction) params.prediction = prediction;
      if (verificationStatus) params.verificationStatus = verificationStatus;
      if (algorithm) params.algorithm = algorithm;
      if (dateFrom) params.dateFrom = dateFrom;
      if (dateTo) params.dateTo = dateTo;
      params.sortBy = 'createdAt';
      params.sortOrder = sortOrder;

      const res = await api.get('/predictions', { params });
      setItems(res.data?.data || []);
      setPagination(res.data?.pagination || null);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load history.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => loadHistory(page), 250);
    return () => clearTimeout(timer);
  }, [search, prediction, verificationStatus, algorithm, dateFrom, dateTo, sortOrder, page]);

  const toggleBookmark = async (item) => {
    try {
      if (item.isBookmarked) {
        await api.delete(`/bookmarks/${item.id}`);
        addToast('Bookmark removed.', 'info');
      } else {
        await api.post('/bookmarks', { predictionId: item.id });
        addToast('Analysis bookmarked.', 'success');
      }
      loadHistory(page);
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Bookmark update failed.'), 'error');
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.delete(`/predictions/${deleteTarget.id}`);
      addToast('Analysis deleted.', 'success');
      setDeleteTarget(null);
      loadHistory(page);
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Delete failed.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Prediction History"
        subtitle="Search, filter, bookmark, and export your past news analyses"
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={async () => {
              try {
                await downloadAuthenticatedFile('/reports/history/csv', 'verifiai-my-history.csv');
              } catch (err) {
                addToast(getApiErrorMessage(err, 'CSV export failed.'), 'error');
              }
            }}
          >
            <FileDown className="w-4 h-4" /> Export CSV
          </Button>
        }
      />

      {/* Filters */}
      <Card className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        <input
          type="search"
          placeholder="Search headline..."
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm lg:col-span-2"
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
        <select
          value={algorithm}
          onChange={(e) => {
            setPage(1);
            setAlgorithm(e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
        >
          <option value="">All Algorithms</option>
          <option value="logistic_regression">Logistic Regression</option>
          <option value="naive_bayes">Multinomial Naive Bayes</option>
          <option value="passive_aggressive">Passive Aggressive</option>
        </select>
        <select
          value={verificationStatus}
          onChange={(e) => {
            setPage(1);
            setVerificationStatus(e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
        >
          <option value="">All Verification Statuses</option>
          <option value="Supporting Fact-Check Evidence Found">Supporting Fact-Check</option>
          <option value="Contradictory Fact-Check Evidence Found">Contradictory Fact-Check</option>
          <option value="Related News Found">Related News Found</option>
          <option value="Insufficient Evidence">Insufficient Evidence</option>
          <option value="Not Requested">Not Requested</option>
        </select>
        <div className="flex gap-2">
          <input
            type="date"
            aria-label="From date"
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
            className="w-1/2 px-2 py-2 rounded-lg border border-borderSubtle text-xs"
          />
          <input
            type="date"
            aria-label="To date"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
            className="w-1/2 px-2 py-2 rounded-lg border border-borderSubtle text-xs"
          />
        </div>
        <select
          aria-label="Sort order"
          value={sortOrder}
          onChange={(e) => {
            setPage(1);
            setSortOrder(e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
        >
          <option value="desc">Newest First</option>
          <option value="asc">Oldest First</option>
        </select>
      </Card>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => loadHistory(page)} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No matching analyses"
          description="Try clearing your filters or run a new analysis."
          action={
            <Link to="/app/analyze">
              <Button size="sm">Analyze News</Button>
            </Link>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-4 py-3">Headline</th>
                  <th className="px-4 py-3">Prediction</th>
                  <th className="px-4 py-3">Probability</th>
                  <th className="px-4 py-3">Algorithm</th>
                  <th className="px-4 py-3">Verification</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3 font-medium text-navy max-w-xs truncate">
                      {item.headline}
                    </td>
                    <td className="px-4 py-3">
                      <PredictionBadge label={item.predictedLabel} />
                    </td>
                    <td className="px-4 py-3">
                      {item.modelProbability != null
                        ? `${(item.modelProbability * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="px-4 py-3 text-textSecondary">{item.algorithm}</td>
                    <td className="px-4 py-3">
                      <VerificationBadge status={item.verificationStatus} />
                    </td>
                    <td className="px-4 py-3 text-textSecondary">
                      {new Date(item.createdAt).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link
                          to={`/app/results/${item.id}`}
                          title="View Details"
                          className="p-1.5 rounded hover:bg-slate-100 text-primary"
                        >
                          <Eye className="w-4 h-4" />
                        </Link>
                        <button
                          type="button"
                          title="Toggle Bookmark"
                          onClick={() => toggleBookmark(item)}
                          className={`p-1.5 rounded hover:bg-slate-100 ${
                            item.isBookmarked ? 'text-warning' : 'text-slate-400'
                          }`}
                        >
                          <Bookmark className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          title="Download PDF"
                          onClick={async () => {
                            try {
                              await downloadAuthenticatedFile(
                                `/reports/predictions/${item.id}/pdf`,
                                `verifiai-report-${item.id}.pdf`
                              );
                            } catch (err) {
                              addToast(getApiErrorMessage(err, 'PDF download failed.'), 'error');
                            }
                          }}
                          className="p-1.5 rounded hover:bg-slate-100 text-navy"
                        >
                          <FileDown className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          title="Delete Analysis"
                          onClick={() => setDeleteTarget(item)}
                          className="p-1.5 rounded hover:bg-red-50 text-danger"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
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
        title="Delete Analysis Record"
        message="Are you sure you want to permanently delete this analysis? Any associated bookmark will also be removed."
        confirmLabel="Delete"
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
