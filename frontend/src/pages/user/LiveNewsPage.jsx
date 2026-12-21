import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ExternalLink, Info, RefreshCw, SearchCheck, ShieldAlert } from 'lucide-react';
import api, { getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  PageHeader,
} from '../../components/ui/Primitives';

export default function LiveNewsPage() {
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [feedData, setFeedData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');

  const loadFeed = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/verification/live-feed');
      setFeedData(res.data?.data);
    } catch (err) {
      const msg = getApiErrorMessage(err, 'Unable to load live RSS headlines.');
      setError(msg);
      addToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFeed();
  }, []);

  const headlines = feedData?.headlines || [];
  const sources = Array.from(new Set(headlines.map((h) => h.publisher).filter(Boolean)));
  const filtered = headlines.filter((h) => {
    const matchesSource = !sourceFilter || h.publisher === sourceFilter;
    const matchesSearch =
      !search.trim() ||
      `${h.title} ${h.summary || ''}`.toLowerCase().includes(search.trim().toLowerCase());
    return matchesSource && matchesSearch;
  });

  const handleAnalyze = (item) => {
    navigate('/app/analyze', {
      state: {
        headline: item.title || '',
        articleText: item.summary ? `${item.title}. ${item.summary}` : item.title || '',
        sourceName: item.publisher || '',
        sourceUrl: item.url || '',
      },
    });
  };

  const handleVerify = (item) => {
    navigate('/app/verify', {
      state: {
        headline: item.title || '',
        claim: item.summary || '',
      },
    });
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <PageHeader
        title="Live News Explorer"
        subtitle="Browse real-time headlines from approved RSS feeds and send any story to Analyze News or Verify Claim"
        actions={
          <Button variant="secondary" size="sm" onClick={loadFeed} disabled={loading}>
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </Button>
        }
      />

      <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 flex items-start gap-3 text-xs text-slate-700">
        <Info className="w-4 h-4 text-primary shrink-0 mt-0.5" />
        <div>
          <strong>RSS Snippet Disclosure:</strong> Live News Explorer retrieves only public RSS
          headlines and short summaries (never bypassing paywalls or scraping full copyrighted
          articles).
          {feedData?.retrievedAt && (
            <span className="ml-2 text-navy font-medium">
              Last refreshed: {new Date(feedData.retrievedAt).toLocaleTimeString()}
            </span>
          )}
        </div>
      </div>

      <Card className="p-4 flex flex-col sm:flex-row gap-3">
        <input
          type="search"
          placeholder="Search live headlines..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 px-3 py-2 rounded-lg border border-borderSubtle text-sm"
        />
        <select
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="px-3 py-2 rounded-lg border border-borderSubtle text-sm bg-white"
        >
          <option value="">All Sources</option>
          {sources.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </Card>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadFeed} />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No live headlines available"
          description="Check your internet connection or clear your search/source filters."
          action={
            <Button size="sm" variant="secondary" onClick={loadFeed}>
              Retry Feed
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((item, idx) => (
            <Card key={idx} className="p-5 flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2 text-xs text-textSecondary">
                  <span className="font-semibold text-navy">{item.publisher}</span>
                  <span>{item.publishedAt || 'Recent'}</span>
                </div>
                <h2 className="text-base font-semibold text-navy leading-snug">{item.title}</h2>
                {item.summary && (
                  <p className="text-xs text-textSecondary line-clamp-3 leading-relaxed">
                    {item.summary}
                  </p>
                )}
              </div>

              <div className="pt-3 border-t border-borderSubtle flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" onClick={() => handleAnalyze(item)}>
                    <SearchCheck className="w-3.5 h-3.5" /> Analyze News
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => handleVerify(item)}>
                    <ShieldAlert className="w-3.5 h-3.5" /> Verify Claim
                  </Button>
                </div>
                {item.url && (
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                  >
                    Source <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
