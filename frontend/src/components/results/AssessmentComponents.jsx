import React, { useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  HelpCircle,
  Info,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { Button, Card, PredictionBadge, VerificationBadge } from '../ui/Primitives';

const ALGO_EXPLANATIONS = {
  logistic_regression:
    'Logistic Regression computes a weighted linear combination of TF-IDF n-gram features and passes it through a sigmoid function to estimate class probabilities.',
  naive_bayes:
    'Multinomial Naive Bayes applies Bayes’ theorem over TF-IDF token frequencies, assuming conditional feature independence to compute class probabilities.',
  passive_aggressive:
    'Passive Aggressive Classifier is a margin-based online linear classifier. It outputs a signed decision margin rather than calibrated probabilities.',
};

const ALGO_HUMAN_NAMES = {
  ensemble: 'Ensemble — Majority Voting',
  logistic_regression: 'Logistic Regression',
  naive_bayes: 'Multinomial Naive Bayes',
  passive_aggressive: 'Passive Aggressive Classifier',
};

export function OverallAssessmentBanner({ assessment }) {
  if (!assessment) return null;
  const overall = assessment.overallAssessment || 'Unable to Confirm';
  const aiStatus = assessment.aiPredictionStatus || 'Unavailable';
  const evStatus = assessment.evidenceVerificationStatus || 'Insufficient Evidence';

  let toneClasses = 'bg-amber-50/70 border-amber-300 text-navy';
  let Icon = HelpCircle;
  let iconColor = 'text-warning';

  if (overall === 'Supported by Evidence') {
    toneClasses = 'bg-green-50/70 border-green-300 text-navy';
    Icon = ShieldCheck;
    iconColor = 'text-success';
  } else if (
    overall === 'Contradicted by Evidence' ||
    overall === 'Likely Fake — Not Independently Verified'
  ) {
    toneClasses = 'bg-red-50/70 border-red-300 text-navy';
    Icon = ShieldAlert;
    iconColor = 'text-danger';
  } else if (overall === 'Likely Real — Not Independently Verified') {
    toneClasses = 'bg-blue-50/70 border-blue-300 text-navy';
    Icon = Info;
    iconColor = 'text-primary';
  }

  return (
    <Card className={`p-6 border-2 ${toneClasses}`} role="region" aria-label="Final Result">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-5">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-xl bg-white border border-borderSubtle flex items-center justify-center shrink-0 shadow-sm">
            <Icon className={`w-6 h-6 ${iconColor}`} />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
              Final Result
            </div>
            <h2 className="text-2xl sm:text-3xl font-bold text-navy mt-0.5 leading-snug">
              {overall}
            </h2>
            <p className="text-sm sm:text-base text-textPrimary/90 mt-2 leading-relaxed max-w-3xl">
              {assessment.oneSentenceSummary || assessment.plainLanguageExplanation}
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row lg:flex-col gap-3 shrink-0 bg-white/95 p-4 rounded-xl border border-borderSubtle">
          <div>
            <div className="text-xs font-semibold text-textSecondary mb-1">AI Prediction</div>
            <PredictionBadge label={aiStatus} />
            {assessment?.modelAgreement?.predictionTendency &&
              aiStatus === 'Insufficient confident predictions' && (
                <div className="text-[11px] text-textSecondary mt-1">
                  Tendency: {assessment.modelAgreement.predictionTendency} (
                  {assessment.modelAgreement.overallConfidenceStatus || 'Low'} confidence)
                </div>
              )}
          </div>
          <div>
            <div className="text-xs font-semibold text-textSecondary mb-1">
              Evidence Verification
            </div>
            <VerificationBadge status={evStatus} />
          </div>
        </div>
      </div>

      {Array.isArray(assessment.warnings) && assessment.warnings.length > 0 && (
        <div className="mt-4 pt-3 border-t border-slate-200/80 space-y-1.5">
          {assessment.warnings.map((w, idx) => (
            <div key={idx} className="flex items-start gap-2 text-xs text-amber-900">
              <AlertCircle className="w-4 h-4 text-warning shrink-0 mt-0.5" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

export function SimpleWhyAndComparisonSection({ data, assessment }) {
  const models = data?.comparisonResults || [];
  const agreement = assessment?.modelAgreement || {};

  return (
    <Card className="p-6 space-y-5">
      <div>
        <h3 className="text-lg font-semibold text-navy">Why this result was generated</h3>
        <p className="text-sm text-textPrimary mt-1 leading-relaxed">
          {assessment?.plainLanguageExplanation}
        </p>
        {agreement.voteSummarySentence && (
          <p className="text-sm font-medium text-navy mt-2">{agreement.voteSummarySentence}</p>
        )}
      </div>

      {models.length > 0 && (
        <div className="overflow-x-auto border border-borderSubtle rounded-xl">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
              <tr>
                <th className="px-4 py-3">AI Model</th>
                <th className="px-4 py-3">Prediction</th>
                <th className="px-4 py-3">Model Probability</th>
                <th className="px-4 py-3">Execution Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle">
              {models.map((m) => (
                <tr key={m.algorithm} className="bg-white">
                  <td className="px-4 py-3 font-medium text-navy">
                    {ALGO_HUMAN_NAMES[m.algorithm] || m.displayName || m.algorithm}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <PredictionBadge
                        label={
                          (m.rawPrediction || m.predictedLabel) === 'Potentially Fake'
                            ? 'Likely Fake'
                            : m.rawPrediction || m.predictedLabel
                        }
                      />
                      {m.confidenceStatus === 'Low confidence' && (
                        <span className="text-[11px] px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200">
                          Low confidence
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-textSecondary">
                    {m.supportsProbability && m.modelProbability != null
                      ? `${(m.modelProbability * 100).toFixed(1)}%`
                      : 'Not available for this model'}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs font-medium ${
                        m.executionStatus === 'Failed' ? 'text-danger' : 'text-success'
                      }`}
                    >
                      {m.executionStatus || 'Executed'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="text-xs text-textSecondary">
        Note: Model agreement reflects how many AI text classifiers agreed with each other; it is
        not the probability that the news is factually true.
      </p>
    </Card>
  );
}

function EvidenceGroupCard({ item }) {
  const rel = item.evidenceRelationship || 'Related Information';
  return (
    <div className="p-4 rounded-xl border border-borderSubtle bg-canvas space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-semibold text-navy">{item.publisher || 'Unknown Source'}</span>
        <span className="text-textSecondary">{item.publishedAt || 'Date unavailable'}</span>
      </div>
      <h5 className="text-sm font-semibold text-navy">{item.claimText || item.title}</h5>
      {(item.summary || item.rating) && (
        <p className="text-xs text-textSecondary leading-relaxed">
          {item.rating ? `Original Publisher Rating: ${item.rating}. ` : ''}
          {item.summary || ''}
        </p>
      )}
      <div className="pt-1 flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="text-textSecondary">
          <strong className="text-navy">{rel}:</strong>{' '}
          {item.relationshipExplanation ||
            'Discusses related entities; verify full article context.'}
        </span>
        {item.url && (
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-medium text-primary hover:underline shrink-0"
          >
            Original Source <ExternalLink className="w-3 h-3" />
          </a>
        )}
      </div>
    </div>
  );
}

export function EvidenceVerificationSection({
  verification,
  verificationStatus,
  onRetry,
  retrying = false,
}) {
  const fcList = verification?.factCheckResults || [];
  const newsList = verification?.relatedArticles || [];
  const allItems = [...fcList, ...newsList];

  const supportsItems = allItems.filter((i) => i.evidenceRelationship === 'Supports This News');
  const contradictsItems = allItems.filter(
    (i) => i.evidenceRelationship === 'Contradicts This News'
  );
  const relatedItems = allItems.filter(
    (i) =>
      i.evidenceRelationship !== 'Supports This News' &&
      i.evidenceRelationship !== 'Contradicts This News'
  );

  const isUnavailable = verificationStatus === 'Verification Service Unavailable';

  return (
    <Card className="p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold text-navy">Supporting & Related Evidence</h3>
          <p className="text-xs text-textSecondary">
            Fact-check records: {fcList.length} • Related news articles: {newsList.length}
          </p>
        </div>
        {onRetry && (isUnavailable || verificationStatus === 'Not Requested') && (
          <Button size="sm" variant="secondary" onClick={onRetry} disabled={retrying}>
            <RefreshCw className={`w-3.5 h-3.5 ${retrying ? 'animate-spin' : ''}`} />
            {retrying ? 'Retrying...' : 'Retry Verification'}
          </Button>
        )}
      </div>

      {fcList.length === 0 && (
        <div className="p-3.5 rounded-lg bg-slate-50 border border-borderSubtle text-xs text-textSecondary">
          No matching fact-check records were found for this claim. Zero fact-check records does not
          mean the claim is fake.
        </div>
      )}

      {supportsItems.length > 0 && (
        <div className="space-y-3">
          <h4 className="text-sm font-semibold text-success">
            Supports This News ({supportsItems.length})
          </h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {supportsItems.map((item, idx) => (
              <EvidenceGroupCard key={`sup-${idx}`} item={item} />
            ))}
          </div>
        </div>
      )}

      {contradictsItems.length > 0 && (
        <div className="space-y-3">
          <h4 className="text-sm font-semibold text-danger">
            Contradicts This News ({contradictsItems.length})
          </h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {contradictsItems.map((item, idx) => (
              <EvidenceGroupCard key={`con-${idx}`} item={item} />
            ))}
          </div>
        </div>
      )}

      <div className="space-y-3">
        <h4 className="text-sm font-semibold text-navy">
          Related Information ({relatedItems.length})
        </h4>
        {relatedItems.length === 0 ? (
          <div className="p-4 rounded-lg bg-canvas border border-borderSubtle text-sm text-textSecondary">
            No related news articles were retrieved.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {relatedItems.map((item, idx) => (
              <EvidenceGroupCard key={`rel-${idx}`} item={item} />
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}

export function RecommendedActionsCard({ actions = [] }) {
  if (!actions.length) return null;
  return (
    <Card className="p-6 space-y-3 border-blue-200 bg-blue-50/30">
      <div className="flex items-center gap-2">
        <Sparkles className="w-5 h-5 text-primary" />
        <h3 className="text-lg font-semibold text-navy">Recommended Next Action</h3>
      </div>
      <ul className="space-y-2 text-sm text-textPrimary">
        {actions.map((act, i) => (
          <li key={i} className="flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-primary shrink-0 mt-0.5" />
            <span>{act}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function ModelComparisonCards({ data, assessment }) {
  const [expandedAlgo, setExpandedAlgo] = useState(null);
  const models = data?.comparisonResults || [];
  const agreement = assessment?.modelAgreement || {};
  const techWarnings = assessment?.technicalWarnings || [];

  if (!models.length) return null;

  const totalExec = Math.max(1, agreement.executedCount || models.length);
  const fakePct = Math.round(((agreement.fakeCount || 0) / totalExec) * 100);
  const realPct = Math.round(((agreement.realCount || 0) / totalExec) * 100);
  const uncPct = Math.max(0, 100 - fakePct - realPct);

  return (
    <Card className="p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h3 className="text-lg font-semibold text-navy">Technical Model Analysis & Ensemble</h3>
          <p className="text-xs text-textSecondary">
            Votes: {agreement.realCount || 0} Real • {agreement.fakeCount || 0} Fake •{' '}
            {agreement.uncertainCount || 0} Uncertain • {agreement.failedCount || 0} Failed
          </p>
        </div>
        <span className="px-3 py-1 rounded-full bg-slate-100 text-xs font-semibold text-navy">
          {agreement.status}: {agreement.summary}
        </span>
      </div>

      {techWarnings.length > 0 && (
        <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
          {techWarnings.map((tw, idx) => (
            <div key={idx}>{tw}</div>
          ))}
        </div>
      )}

      {/* Horizontal Vote Bar */}
      <div className="h-2.5 w-full rounded-full bg-slate-200 overflow-hidden flex">
        {fakePct > 0 && <div className="bg-danger h-full" style={{ width: `${fakePct}%` }} />}
        {realPct > 0 && <div className="bg-primary h-full" style={{ width: `${realPct}%` }} />}
        {uncPct > 0 && <div className="bg-warning h-full" style={{ width: `${uncPct}%` }} />}
      </div>

      {/* Individual Model Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {models.map((m) => {
          const isSelected = m.algorithm === data?.algorithm;
          const humanName = ALGO_HUMAN_NAMES[m.algorithm] || m.displayName || m.algorithm;
          const isExpanded = expandedAlgo === m.algorithm;

          return (
            <div
              key={m.algorithm}
              className={`p-4 rounded-xl border flex flex-col justify-between space-y-3 ${
                isSelected ? 'border-primary bg-blue-50/20' : 'border-borderSubtle bg-white'
              }`}
            >
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="font-semibold text-navy text-sm">{humanName}</h4>
                    <div className="text-[11px] text-textSecondary">
                      Version: {m.modelVersion || data?.modelVersion || 'N/A'} • {m.latencyMs} ms
                    </div>
                  </div>
                  {isSelected && (
                    <span className="px-2 py-0.5 rounded-full bg-blue-100 text-primary text-[10px] font-semibold shrink-0">
                      Selected Model
                    </span>
                  )}
                </div>

                <div className="space-y-1.5">
                  <PredictionBadge label={m.rawPrediction || m.predictedLabel} />
                  <div className="text-[11px] text-textSecondary space-y-0.5">
                    <div>
                      Confidence:{' '}
                      <span className="font-medium text-navy">
                        {m.confidenceStatus || 'Accepted'}
                      </span>
                      {m.confidenceThreshold != null && (
                        <span> (threshold: {m.supportsProbability ? `${(m.confidenceThreshold * 100).toFixed(0)}%` : m.confidenceThreshold})</span>
                      )}
                    </div>
                    <div>
                      Accepted Output:{' '}
                      <span className="font-medium text-navy">
                        {m.acceptedPrediction || m.predictedLabel}
                      </span>{' '}
                      • {m.executionStatus || 'Executed'}
                    </div>
                  </div>
                </div>

                {m.supportsProbability && m.modelProbability != null ? (
                  <div className="space-y-2 text-xs">
                    <div>
                      <div className="flex justify-between mb-1">
                        <span className="text-textSecondary">Predicted Class Probability</span>
                        <span className="font-semibold text-navy">
                          {(m.modelProbability * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                        <div
                          className="h-full bg-primary rounded-full"
                          style={{ width: `${(m.modelProbability * 100).toFixed(1)}%` }}
                        />
                      </div>
                    </div>
                    {m.fakeProbability != null && m.realProbability != null && (
                      <div className="grid grid-cols-2 gap-2 pt-1 text-[11px] text-textSecondary">
                        <div>Fake: {(m.fakeProbability * 100).toFixed(1)}%</div>
                        <div className="text-right">Real: {(m.realProbability * 100).toFixed(1)}%</div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-borderSubtle text-xs text-textSecondary space-y-1">
                    <div>Probability unavailable — this model uses a linear decision margin.</div>
                    {m.decisionMargin != null && (
                      <div className="font-medium text-navy">
                        Decision Margin: {m.decisionMargin}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="pt-2 border-t border-borderSubtle">
                <button
                  type="button"
                  onClick={() => setExpandedAlgo(isExpanded ? null : m.algorithm)}
                  className="flex items-center justify-between w-full text-xs font-medium text-primary hover:underline"
                >
                  <span>How this algorithm works</span>
                  {isExpanded ? (
                    <ChevronUp className="w-3.5 h-3.5" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5" />
                  )}
                </button>
                {isExpanded && (
                  <p className="mt-2 text-xs text-textSecondary leading-relaxed">
                    {ALGO_EXPLANATIONS[m.algorithm] || 'Supervised text classification pipeline.'}
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

export function TechnicalDetailsAccordion({ data, verification, assessment, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen);
  const nlp = data?.nlpInsights || {};
  const signals = nlp.modelFeatureSignals || [];
  const providerStatus = verification?.providerStatus || {};
  const allEvidence = [
    ...(verification?.factCheckResults || []),
    ...(verification?.relatedArticles || []),
  ];

  return (
    <Card className="overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="w-full px-6 py-4 flex items-center justify-between text-left hover:bg-slate-50 transition-colors"
      >
        <div>
          <h3 className="text-base font-semibold text-navy">Technical Analysis Details</h3>
          <p className="text-xs text-textSecondary">
            NLP preprocessing, TF-IDF signals, model version, latency, queries, and API status
          </p>
        </div>
        {open ? (
          <ChevronUp className="w-5 h-5 text-textSecondary" />
        ) : (
          <ChevronDown className="w-5 h-5 text-textSecondary" />
        )}
      </button>

      {open && (
        <div className="px-6 pb-6 pt-3 border-t border-borderSubtle space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
            {data?.algorithm && (
              <div className="p-3 rounded-lg bg-canvas">
                <div className="text-textSecondary">Primary Classifier</div>
                <div className="font-semibold text-navy mt-0.5">
                  {ALGO_HUMAN_NAMES[data.algorithm] || data.algorithm} ({data.modelVersion || 'N/A'})
                </div>
              </div>
            )}
            <div className="p-3 rounded-lg bg-canvas">
              <div className="text-textSecondary">Training Corpus</div>
              <div className="font-semibold text-navy mt-0.5">ISOT Fake News Dataset (English)</div>
            </div>
            {data?.inputWordCount != null && (
              <div className="p-3 rounded-lg bg-canvas">
                <div className="text-textSecondary">Input Size</div>
                <div className="font-semibold text-navy mt-0.5">
                  {data.inputWordCount} words • {data.inputCharCount} chars
                </div>
              </div>
            )}
            {nlp.processedWordCount != null && (
              <div className="p-3 rounded-lg bg-canvas">
                <div className="text-textSecondary">NLP Processed Tokens</div>
                <div className="font-semibold text-navy mt-0.5">
                  {nlp.processedWordCount} tokens ({nlp.uniqueTermCount} unique)
                </div>
              </div>
            )}
            {data?.processingTimeMs != null && (
              <div className="p-3 rounded-lg bg-canvas">
                <div className="text-textSecondary">Total Processing Duration</div>
                <div className="font-semibold text-navy mt-0.5">{data.processingTimeMs} ms</div>
              </div>
            )}
            {data?.decisionMargin != null && (
              <div className="p-3 rounded-lg bg-canvas">
                <div className="text-textSecondary">Linear Decision Margin</div>
                <div className="font-semibold text-navy mt-0.5">{data.decisionMargin}</div>
              </div>
            )}
            {verification?.query && (
              <div className="p-3 rounded-lg bg-canvas sm:col-span-2">
                <div className="text-textSecondary">Generated Search Queries</div>
                <div className="font-semibold text-navy mt-0.5 break-words">
                  {(verification.searchQueries || [verification.query]).join('  |  ')}
                </div>
              </div>
            )}
            {providerStatus?.rssFeeds && (
              <div className="p-3 rounded-lg bg-canvas">
                <div className="text-textSecondary">External API Status</div>
                <div className="font-semibold text-navy mt-0.5">
                  Fact-Check: {providerStatus.factCheckApi?.status || 'n/a'} • RSS:{' '}
                  {providerStatus.rssFeeds?.status || 'n/a'}
                </div>
              </div>
            )}
          </div>

          {signals.length > 0 && (
            <div>
              <div className="text-xs font-semibold text-navy mb-2">
                TF-IDF Model Feature Contributions (Statistical Signals Only)
              </div>
              <div className="flex flex-wrap gap-1.5">
                {signals.map((sig, i) => (
                  <span
                    key={i}
                    className={`px-2 py-0.5 rounded text-xs border ${
                      sig.direction === 'fake_signal'
                        ? 'bg-red-50 text-red-800 border-red-200'
                        : 'bg-blue-50 text-blue-800 border-blue-200'
                    }`}
                  >
                    {sig.term} ({sig.direction === 'fake_signal' ? 'fake' : 'real'}: {sig.impact})
                  </span>
                ))}
              </div>
            </div>
          )}

          {allEvidence.length > 0 && (
            <div>
              <div className="text-xs font-semibold text-navy mb-2">
                Evidence Relevance Scores
              </div>
              <div className="space-y-1 text-xs text-textSecondary">
                {allEvidence.map((ev, i) => (
                  <div key={i} className="flex justify-between gap-2 border-b border-borderSubtle py-1">
                    <span className="truncate">{ev.title}</span>
                    <span className="shrink-0 font-medium text-navy">
                      {((ev.relevanceScore || 0) * 100).toFixed(1)}% ({ev.relevanceTier || 'Low'})
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {Array.isArray(assessment?.reasoningDetails) && (
            <ul className="space-y-1 text-xs text-textSecondary border-t border-borderSubtle pt-3">
              {assessment.reasoningDetails.map((r, i) => (
                <li key={i}>• {r}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  );
}
