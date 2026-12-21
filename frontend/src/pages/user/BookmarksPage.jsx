import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, FileDown, BookmarkMinus } from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
  Pagination,
  PredictionBadge,
} from '../../components/ui/Primitives';

export default function BookmarksPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);

  const loadBookmarks = async (targetPage = page) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/bookmarks', {
        params: { page: targetPage, limit: 10, search: search.trim() || undefined },
      });
      setItems(res.data?.data || []);
      setPagination(res.data?.pagination || null);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load saved analyses.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => loadBookmarks(page), 250);
    return () => clearTimeout(t);
  }, [search, page]);

  const removeBookmark = async (bookmarkId) => {
    try {
      await api.delete(`/bookmarks/${bookmarkId}`);
      addToast('Bookmark removed.', 'info');
      loadBookmarks(page);
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to remove bookmark.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Saved Analyses" subtitle="Bookmarked news predictions for quick reference" />

      <Card className="p-4">
        <input
          type="search"
          placeholder="Search saved headlines..."
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
          className="w-full sm:w-80 px-3 py-2 rounded-lg border border-borderSubtle text-sm"
        />
      </Card>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => loadBookmarks(page)} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No saved analyses"
          description="Bookmark any analysis from the result page or history table."
          action={
            <Link to="/app/history">
              <Button size="sm" variant="secondary">Browse History</Button>
            </Link>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="divide-y divide-borderSubtle">
            {items.map((item) => (
              <div
                key={item.bookmarkId}
                className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-slate-50/50"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <PredictionBadge label={item.prediction?.predictedLabel} />
                    <span className="text-xs text-textSecondary">
                      Saved {new Date(item.bookmarkedAt).toLocaleDateString()}
                    </span>
                  </div>
                  <h3 className="font-medium text-navy truncate">{item.prediction?.headline}</h3>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Link to={`/app/results/${item.prediction?.id}`}>
                    <Button size="sm" variant="secondary">
                      <Eye className="w-4 h-4" /> View
                    </Button>
                  </Link>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={async () => {
                      try {
                        await downloadAuthenticatedFile(
                          `/reports/predictions/${item.prediction?.id}/pdf`,
                          `verifiai-report-${item.prediction?.id}.pdf`
                        );
                      } catch (err) {
                        addToast(getApiErrorMessage(err, 'PDF download failed.'), 'error');
                      }
                    }}
                  >
                    <FileDown className="w-4 h-4" /> PDF
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => removeBookmark(item.bookmarkId)}
                    title="Remove Bookmark"
                  >
                    <BookmarkMinus className="w-4 h-4 text-danger" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
}
