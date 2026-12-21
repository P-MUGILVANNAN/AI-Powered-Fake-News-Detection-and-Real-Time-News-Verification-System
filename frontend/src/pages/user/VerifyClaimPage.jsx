import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  HelpCircle,
  Radio,
  RefreshCw,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import api, { getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { Button, Card, PageHeader, VerificationBadge } from '../../components/ui/Primitives';
import { RecommendedActionsCard } from '../../components/results/AssessmentComponents';

const EXAMPLE_CLAIMS = [
  'India successfully landed Chandrayaan-3 on the Moon on August 23, 2023.',
  'Sydney is the capital of Australia.',
  'The Great Wall of China is visible from the Moon with the naked eye.',
  'An unverified company will open the worlds largest AI research centre in Chennai in 2027.',
];

function VerdictIcon({ verdict }) {
  if (verdict === 'Supported by Evidence') {
    return <ShieldCheck className="w-7 h-7 text-success shrink-0" />;
  }
  if (verdict === 'Contradicted by Evidence') {
    return <XCircle className="w-7 h-7 text-danger shrink-0" />;
  }
  if (verdict === 'Verification Unavailable') {
    return <AlertTriangle className="w-7 h-7 text-textSecondary shrink-0" />;
  }
  return <HelpCircle className="w-7 h-7 text-warning shrink-0" />;
}

function getVerdictTheme(verdict) {
  if (verdict === 'Supported by Evidence') return 'bg-green-50/80 border-green-300';
  if (verdict === 'Contradicted by Evidence') return 'bg-red-50/80 border-red-300';
  if (verdict === 'Verification Unavailable') return 'bg-slate-50 border-slate-300';
  return 'bg-amber-50/80 border-amber-300';
}

function EvidenceItemCard({ item }) {
  const rel = item.evidenceRelationship || 'Related Information';
  let relBadge = 'bg-slate-100 text-navy border-slate-200';
  if (rel === 'Supports This News') relBadge = 'bg-green-50 text-success border-green-200';
  else if (rel === 'Contradicts This News') relBadge = 'bg-red-50 text-danger border-red-200';

  return (
    <div className="p-4 rounded-xl border border-borderSubtle bg-white space-y-2.5 min-w-0 max-w-full">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <span className="font-semibold text-navy truncate">{item.publisher || 'External Source'}</span>
          <span className={`px-2 py-0.5 rounded-full border text-[11px] font-medium ${relBadge}`}>
            {rel}
          </span>
        </div>
        <span className="text-textSecondary shrink-0">{item.publishedAt || 'Date unavailable'}</span>
      </div>

      <h4 className="text-sm font-semibold text-navy [overflow-wrap:anywhere]">
        {item.claimText || item.title}
      </h4>

      {(item.rating || item.summary) && (
        <p className="text-xs text-textSecondary leading-relaxed [overflow-wrap:anywhere]">
          {item.rating ? `Publisher Rating: ${item.rating}. ` : ''}
          {item.summary || ''}
        </p>
      )}

      {item.relationshipExplanation && (
        <p className="text-xs text-textPrimary bg-canvas px-3 py-2 rounded-lg border border-borderSubtle [overflow-wrap:anywhere]">
          {item.relationshipExplanation}
        </p>
      )}

      {item.url && (
        <div className="pt-1 flex justify-end">
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary hover:underline"
          >
            View Original Source <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      )}
    </div>
  );
}

export default function VerifyClaimPage() {
  const { addToast } = useToast();
  const location = useLocation();
  const navigate = useNavigate();

  const [claimInput, setClaimInput] = useState('');
  const [contextInput, setContextInput] = useState('');
  const [sourceUrl, setSourceUrl] = useState('');
  const [publicationDate, setPublicationDate] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState('supporting');
  const [showTechnical, setShowTechnical] = useState(false);

  const [liveFeed, setLiveFeed] = useState([]);
  const [loadingFeed, setLoadingFeed] = useState(false);

  useEffect(() => {
    if (location.state) {
      const incoming = location.state.claim || location.state.headline || '';
      if (incoming) setClaimInput(incoming);
      if (location.state.headline && location.state.claim) {
        setContextInput(location.state.claim);
      }
    }
  }, [location.state]);

  const loadLiveHeadlines = async () => {
    setLoadingFeed(true);
    try {
      const res = await api.get('/verification/live-feed');
      const items = res.data?.data?.headlines || [];
      setLiveFeed(items);
      if (!items.length) addToast('No live RSS headlines available right now.', 'info');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to fetch live headlines.'), 'error');
    } finally {
      setLoadingFeed(false);
    }
  };

  const runCheck = async () => {
    const trimmed = claimInput.trim();
    if (trimmed.length < 10) {
      setError('Please enter a claim of at least 10 characters to verify.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/verification/check', {
        headline: trimmed.slice(0, 220),
        claim: trimmed,
        articleText: contextInput.trim(),
      });
      const payload = res.data?.data;
      setResult(payload);

      const supCount = payload?.supportingEvidence?.length || 0;
      const conCount = payload?.contradictingEvidence?.length || 0;
      const fcCount = payload?.formalFactChecks?.length || 0;
      if (supCount > 0) setActiveTab('supporting');
      else if (conCount > 0) setActiveTab('contradicting');
      else if (fcCount > 0) setActiveTab('factchecks');
      else setActiveTab('related');

      addToast('Evidence verification completed.', 'success');
    } catch (err) {
      const msg = getApiErrorMessage(err, 'Verification failed.');
      setError(msg);
      addToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (e) => {
    e.preventDefault();
    if (loading) return;
    await runCheck();
  };

  const assessment = result?.assessment;
  const verdict = assessment?.conclusion || 'Unable to Confirm';

  const supportingList =
    result?.supportingEvidence ||
    [...(result?.factCheckResults || []), ...(result?.relatedArticles || [])].filter(
      (i) => i.evidenceRelationship === 'Supports This News'
    );
  const contradictingList =
    result?.contradictingEvidence ||
    [...(result?.factCheckResults || []), ...(result?.relatedArticles || [])].filter(
      (i) => i.evidenceRelationship === 'Contradicts This News'
    );
  const relatedList =
    result?.relatedInformation ||
    (result?.relatedArticles || []).filter(
      (i) =>
        i.evidenceRelationship !== 'Supports This News' &&
        i.evidenceRelationship !== 'Contradicts This News'
    );
  const factChecksList = result?.formalFactChecks || result?.factCheckResults || [];

  const tabs = [
    { id: 'supporting', label: 'Supporting Evidence', count: supportingList.length, items: supportingList },
    { id: 'contradicting', label: 'Contradicting Evidence', count: contradictingList.length, items: contradictingList },
    { id: 'related', label: 'Related Information', count: relatedList.length, items: relatedList },
    { id: 'factchecks', label: 'Formal Fact Checks', count: factChecksList.length, items: factChecksList },
  ];
  const currentTab = tabs.find((t) => t.id === activeTab) || tabs[0];

  return (
    <div className="max-w-7xl mx-auto space-y-6 overflow-x-hidden">
      <PageHeader
        title="Verify a Claim"
        subtitle="Check factual claims against Google Fact Check records, news RSS feeds, and reference archives"
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={loadLiveHeadlines}
            disabled={loadingFeed || loading}
            className="whitespace-nowrap shrink-0"
          >
            <Radio className="w-4 h-4 text-primary" />
            {loadingFeed ? 'Fetching Live...' : 'Fetch Live Headlines'}
          </Button>
        }
      />

      {liveFeed.length > 0 && (
        <Card className="p-4 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
            Live Real-Time Headlines (Click to Verify)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {liveFeed.map((item, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => {
                  setClaimInput(item.title || '');
                  setContextInput(item.summary || '');
                }}
                className="text-left p-2.5 rounded-lg border border-borderSubtle hover:border-primary hover:bg-blue-50/40 transition-colors min-w-0"
              >
                <div className="text-xs font-medium text-navy line-clamp-2">{item.title}</div>
                <div className="text-[11px] text-textSecondary mt-0.5 truncate">{item.publisher}</div>
              </button>
            ))}
          </div>
        </Card>
      )}

      <Card className="p-6">
        <form onSubmit={handleVerify} className="space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-danger">
              {error}
            </div>
          )}

          <div>
            <label htmlFor="verify-claim-input" className="block text-sm font-semibold text-navy mb-1.5">
              Enter a claim to verify <span className="text-danger">*</span>
            </label>
            <textarea
              id="verify-claim-input"
              rows={3}
              disabled={loading}
              value={claimInput}
              onChange={(e) => setClaimInput(e.target.value)}
              placeholder="e.g., India successfully landed Chandrayaan-3 on the Moon on August 23, 2023."
              className="w-full px-3.5 py-2.5 rounded-lg border border-borderSubtle text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
            />
            <div className="flex flex-wrap items-center gap-1.5 mt-2">
              <span className="text-xs text-textSecondary mr-1">Examples:</span>
              {EXAMPLE_CLAIMS.map((ex, i) => (
                <button
                  key={i}
                  type="button"
                  disabled={loading}
                  onClick={() => setClaimInput(ex)}
                  className="text-xs px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 text-navy border border-borderSubtle transition-colors text-left"
                >
                  {ex.length > 48 ? `${ex.slice(0, 48)}...` : ex}
                </button>
              ))}
            </div>
          </div>

          <div>
            <button
              type="button"
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline"
            >
              {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              Advanced Options (Optional context, source URL, publication date)
            </button>
            {showAdvanced && (
              <div className="mt-3 p-4 rounded-xl bg-canvas border border-borderSubtle grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="md:col-span-2">
                  <label className="block text-xs font-medium text-navy mb-1">Additional Context</label>
                  <textarea
                    rows={2}
                    disabled={loading}
                    value={contextInput}
                    onChange={(e) => setContextInput(e.target.value)}
                    placeholder="Optional supporting context or excerpt..."
                    className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-xs bg-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-navy mb-1">Source URL</label>
                  <input
                    type="url"
                    disabled={loading}
                    value={sourceUrl}
                    onChange={(e) => setSourceUrl(e.target.value)}
                    placeholder="https://..."
                    className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-xs bg-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-navy mb-1">Publication Date</label>
                  <input
                    type="date"
                    disabled={loading}
                    value={publicationDate}
                    onChange={(e) => setPublicationDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-xs bg-white"
                  />
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={loading}>
              <ShieldAlert className="w-4 h-4" />
              {loading ? 'Retrieving & Checking Evidence...' : 'Verify Claim'}
            </Button>
            {result && (
              <>
                <Button type="button" variant="secondary" onClick={runCheck} disabled={loading}>
                  <RefreshCw className="w-4 h-4" /> Retry Verification
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() =>
                    navigate('/app/analyze', {
                      state: {
                        headline: claimInput.trim().slice(0, 180),
                        articleText: contextInput.trim()
                          ? `${claimInput.trim()}\n\n${contextInput.trim()}`
                          : claimInput.trim(),
                      },
                    })
                  }
                >
                  <SearchCheck className="w-4 h-4" /> Analyze This Claim with AI
                </Button>
              </>
            )}
          </div>
        </form>
      </Card>

      {result && (
        <div className="space-y-6">
          {/* Prominent Verdict Banner */}
          <Card className={`p-6 border-2 ${getVerdictTheme(verdict)} space-y-4`}>
            <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
              <div className="flex items-start gap-3.5 min-w-0">
                <div className="w-11 h-11 rounded-xl bg-white border border-borderSubtle flex items-center justify-center shrink-0">
                  <VerdictIcon verdict={verdict} />
                </div>
                <div className="min-w-0">
                  <div className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
                    Verification Verdict
                  </div>
                  <h2 className="text-2xl font-bold text-navy mt-0.5 [overflow-wrap:anywhere]">
                    {verdict}
                  </h2>
                </div>
              </div>
              <VerificationBadge status={result.status} />
            </div>

            <p className="text-sm text-textPrimary leading-relaxed [overflow-wrap:anywhere]">
              {assessment?.plainLanguageExplanation}
            </p>

            <div className="p-3 rounded-lg bg-white/80 border border-borderSubtle text-xs text-navy [overflow-wrap:anywhere]">
              <span className="font-semibold text-textSecondary">Original Claim: </span>
              {result.claim || claimInput}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
              <div className="p-3 rounded-lg bg-white border border-borderSubtle">
                <div className="text-[11px] text-textSecondary">Supporting Evidence</div>
                <div className="text-lg font-bold text-success">{supportingList.length}</div>
              </div>
              <div className="p-3 rounded-lg bg-white border border-borderSubtle">
                <div className="text-[11px] text-textSecondary">Contradicting Evidence</div>
                <div className="text-lg font-bold text-danger">{contradictingList.length}</div>
              </div>
              <div className="p-3 rounded-lg bg-white border border-borderSubtle">
                <div className="text-[11px] text-textSecondary">Related Information</div>
                <div className="text-lg font-bold text-navy">{relatedList.length}</div>
              </div>
              <div className="p-3 rounded-lg bg-white border border-borderSubtle">
                <div className="text-[11px] text-textSecondary">Verification Date</div>
                <div className="text-xs font-semibold text-navy mt-1">
                  {result.checkedAt ? new Date(result.checkedAt).toLocaleString() : 'Just now'}
                </div>
              </div>
            </div>
          </Card>

          <RecommendedActionsCard actions={assessment?.recommendedActions} />

          {/* Evidence Tabs */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap gap-2 border-b border-borderSubtle pb-3" role="tablist">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={activeTab === tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
                    activeTab === tab.id
                      ? 'bg-primary text-white'
                      : 'bg-canvas text-textSecondary hover:text-navy border border-borderSubtle'
                  }`}
                >
                  {tab.label} ({tab.count})
                </button>
              ))}
            </div>

            {currentTab.items.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {currentTab.items.map((item, idx) => (
                  <EvidenceItemCard key={idx} item={item} />
                ))}
              </div>
            ) : (
              <div className="p-6 text-center rounded-xl bg-canvas border border-borderSubtle text-xs text-textSecondary">
                No items in <strong>{currentTab.label}</strong> for this verification check.
              </div>
            )}
          </Card>

          {/* Expandable Technical Information */}
          <Card className="overflow-hidden">
            <button
              type="button"
              onClick={() => setShowTechnical(!showTechnical)}
              className="w-full px-5 py-4 flex items-center justify-between text-left hover:bg-slate-50 transition-colors"
            >
              <div>
                <h3 className="text-sm font-semibold text-navy">Technical Verification Details</h3>
                <p className="text-xs text-textSecondary">
                  Search queries, external provider status, and processing time
                </p>
              </div>
              {showTechnical ? (
                <ChevronUp className="w-4 h-4 text-textSecondary" />
              ) : (
                <ChevronDown className="w-4 h-4 text-textSecondary" />
              )}
            </button>
            {showTechnical && (
              <div className="px-5 pb-5 pt-3 border-t border-borderSubtle space-y-3 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="p-3 rounded-lg bg-canvas">
                    <div className="text-textSecondary">Processing Time</div>
                    <div className="font-semibold text-navy mt-0.5">
                      {result.processingTimeMs != null ? `${result.processingTimeMs} ms` : 'N/A'}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-canvas">
                    <div className="text-textSecondary">Google Fact Check API</div>
                    <div className="font-semibold text-navy mt-0.5">
                      {result.providerStatus?.factCheckApi?.status || 'N/A'}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-canvas">
                    <div className="text-textSecondary">Reference & RSS Providers</div>
                    <div className="font-semibold text-navy mt-0.5">
                      RSS: {result.providerStatus?.rssFeeds?.status || 'N/A'} • Ref:{' '}
                      {result.providerStatus?.referenceRecords?.status || 'N/A'}
                    </div>
                  </div>
                </div>
                {Array.isArray(result.searchQueries) && result.searchQueries.length > 0 && (
                  <div className="p-3 rounded-lg bg-canvas">
                    <div className="text-textSecondary mb-1">Generated Search Queries</div>
                    <ul className="list-disc pl-4 space-y-0.5 text-navy [overflow-wrap:anywhere]">
                      {result.searchQueries.map((q, idx) => (
                        <li key={idx}>{q}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
