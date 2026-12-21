import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Bookmark,
  FileDown,
  MessageSquare,
  Printer,
  SearchCheck,
} from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  ErrorState,
  LoadingSkeleton,
} from '../../components/ui/Primitives';
import {
  EvidenceVerificationSection,
  ModelComparisonCards,
  OverallAssessmentBanner,
  RecommendedActionsCard,
  SimpleWhyAndComparisonSection,
  TechnicalDetailsAccordion,
} from '../../components/results/AssessmentComponents';

export default function AnalysisResultPage() {
  const { id } = useParams();
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retrying, setRetrying] = useState(false);
  const [activeTab, setActiveTab] = useState('summary');

  const loadResult = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get(`/predictions/${id}`);
      setData(res.data?.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load analysis result.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadResult();
  }, [id]);

  const toggleBookmark = async () => {
    try {
      if (data.isBookmarked) {
        await api.delete(`/bookmarks/${data.id}`);
        setData((prev) => ({ ...prev, isBookmarked: false }));
        addToast('Removed from saved analyses.', 'info');
      } else {
        await api.post('/bookmarks', { predictionId: data.id });
        setData((prev) => ({ ...prev, isBookmarked: true }));
        addToast('Saved to bookmarks.', 'success');
      }
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Bookmark update failed.'), 'error');
    }
  };

  const retryVerification = async () => {
    if (!data) return;
    setRetrying(true);
    try {
      await api.post('/verification/check', {
        headline: data.headline,
        articleText: data.articleText,
        predictionId: data.id,
      });
      await loadResult();
      addToast('Evidence verification refreshed.', 'success');
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Retry verification failed.'), 'error');
    } finally {
      setRetrying(false);
    }
  };

  const handleDownloadPdf = async () => {
    try {
      await downloadAuthenticatedFile(
        `/reports/predictions/${data.id}/pdf`,
        `verifiai-report-${data.id}.pdf`
      );
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to download PDF.'), 'error');
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error} onRetry={loadResult} />;
  if (!data) return null;

  const assessment = data.assessment;
  const verification = data.verification;

  return (
    <div className="max-w-7xl mx-auto space-y-6 overflow-x-hidden">
      {/* 1. News Headline & Report Actions Header */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-5 border-b border-borderSubtle">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 text-xs text-textSecondary mb-1">
            <Link
              to="/app/analyze"
              className="inline-flex items-center gap-1 text-primary hover:underline no-print"
            >
              <ArrowLeft className="w-3.5 h-3.5" /> Back to Analyze News
            </Link>
            <span className="no-print">•</span>
            <span>{new Date(data.createdAt).toLocaleString()}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-navy tracking-tight break-words">
            {data.headline}
          </h1>
        </div>

        <div className="flex flex-wrap gap-2 no-print shrink-0">
          <Button variant="secondary" size="sm" onClick={toggleBookmark}>
            <Bookmark className="w-4 h-4" />
            {data.isBookmarked ? 'Bookmarked' : 'Bookmark'}
          </Button>
          <Button variant="secondary" size="sm" onClick={handleDownloadPdf}>
            <FileDown className="w-4 h-4" /> Download PDF
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            <Printer className="w-4 h-4" /> Print Report
          </Button>
          <Link to={`/app/feedback?predictionId=${data.id}`}>
            <Button variant="secondary" size="sm">
              <MessageSquare className="w-4 h-4" /> Submit Feedback
            </Button>
          </Link>
          <Link to="/app/analyze">
            <Button size="sm">
              <SearchCheck className="w-4 h-4" /> Analyze Another
            </Button>
          </Link>
        </div>
      </div>

      {/* Summary / Technical Analysis Tabs */}
      <div className="flex items-center gap-2 border-b border-borderSubtle no-print" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'summary'}
          onClick={() => setActiveTab('summary')}
          className={`px-4 py-2.5 text-sm font-semibold border-b-2 transition-colors ${
            activeTab === 'summary'
              ? 'border-primary text-primary'
              : 'border-transparent text-textSecondary hover:text-navy'
          }`}
        >
          Summary
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'technical'}
          onClick={() => setActiveTab('technical')}
          className={`px-4 py-2.5 text-sm font-semibold border-b-2 transition-colors ${
            activeTab === 'technical'
              ? 'border-primary text-primary'
              : 'border-transparent text-textSecondary hover:text-navy'
          }`}
        >
          Technical Analysis
        </button>
      </div>

      {activeTab === 'summary' ? (
        <div className="space-y-6">
          {/* 2-5. Final Result, One-Sentence Explanation, AI Prediction, Evidence Verification Status */}
          <OverallAssessmentBanner assessment={assessment} />

          {/* 6. Why this result was generated + Simple Model Comparison Table */}
          <SimpleWhyAndComparisonSection data={data} assessment={assessment} />

          {/* 7. Supporting or Contradicting / Related Evidence */}
          <EvidenceVerificationSection
            verification={verification}
            verificationStatus={data.verificationStatus}
            onRetry={retryVerification}
            retrying={retrying}
          />

          {/* 8. Recommended Next Action */}
          <RecommendedActionsCard actions={assessment?.recommendedActions} />

          {/* 9. Original News Content */}
          <Card className="p-6 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
              Original News Content
            </div>
            <p className="text-sm text-textSecondary whitespace-pre-line leading-relaxed">
              {data.articleText}
            </p>
            {(data.sourceName || data.sourceUrl || data.publicationDate) && (
              <div className="pt-3 border-t border-borderSubtle flex flex-wrap gap-4 text-xs text-textSecondary">
                {data.sourceName && (
                  <span>
                    Source: <strong className="text-navy">{data.sourceName}</strong>
                  </span>
                )}
                {data.publicationDate && (
                  <span>
                    Published: <strong className="text-navy">{data.publicationDate}</strong>
                  </span>
                )}
                {data.sourceUrl && (
                  <span>
                    Reference URL: <strong className="text-navy">{data.sourceUrl}</strong>
                  </span>
                )}
              </div>
            )}
          </Card>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Technical Model Cards, Ensemble Vote Breakdown & Linear Margin Warnings */}
          <ModelComparisonCards data={data} assessment={assessment} />

          {/* Expanded Technical Details (NLP, TF-IDF, Queries, API Status, Relevance) */}
          <TechnicalDetailsAccordion
            data={data}
            verification={verification}
            assessment={assessment}
            defaultOpen={true}
          />
        </div>
      )}

      {/* 10. Report Footer & Responsible AI Disclaimer */}
      <Card className="p-5 bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <p className="text-xs text-textSecondary leading-relaxed max-w-3xl">
          <strong>Responsible AI Disclaimer:</strong> AI predictions identify statistical text
          patterns learned from historical data and do not independently prove factual truth.
          Review original evidence sources before sharing.
        </p>
        <div className="flex gap-2 shrink-0 no-print">
          <Button variant="secondary" size="sm" onClick={handleDownloadPdf}>
            <FileDown className="w-4 h-4" /> PDF
          </Button>
          <Link to="/app/analyze">
            <Button size="sm">New Analysis</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
