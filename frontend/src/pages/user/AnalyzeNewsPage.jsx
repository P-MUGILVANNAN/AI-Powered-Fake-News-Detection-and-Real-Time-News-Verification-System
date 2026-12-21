import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import {
  ChevronDown,
  ChevronUp,
  ClipboardPaste,
  Info,
  Loader2,
  Radio,
  RotateCcw,
  SearchCheck,
  SlidersHorizontal,
  XCircle,
} from 'lucide-react';
import api, { getApiErrorMessage } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Button, Card, PageHeader } from '../../components/ui/Primitives';

const ALGO_DESCRIPTIONS = {
  best: 'Recommended Analysis: Automatically uses the model selected by highest Validation Macro F1-score.',
  ensemble:
    'Ensemble Majority Voting: Combines predictions from all three trained models and discloses any minority disagreement.',
  logistic_regression:
    'Logistic Regression: Uses learned text feature weights to estimate the predicted class probability.',
  naive_bayes:
    'Multinomial Naive Bayes: Uses statistical relationships between text features and news categories.',
  passive_aggressive:
    'Passive Aggressive Classifier: Uses a learned linear decision boundary. Native probability estimation is not supported.',
};

const DEMO_SAMPLES = [
  {
    key: 'real',
    label: 'Factually True News (Demo)',
    headline: 'ISRO Successfully Lands Chandrayaan-3 on the Moon',
    articleText:
      'The Indian Space Research Organisation successfully landed its Chandrayaan-3 spacecraft on the Moon on August 23, 2023. India became the fourth country to achieve a soft landing on the lunar surface and the first to land near the lunar south polar region. The Vikram lander and Pragyan rover were designed to conduct scientific experiments and study the lunar environment.',
    sourceName: 'ISRO (Demo Sample)',
    sourceUrl: 'https://www.isro.gov.in/',
  },
  {
    key: 'fake',
    label: 'Known False Claim (Demo)',
    headline: 'NASA Announces 15 Days of Complete Darkness on Earth',
    articleText:
      'NASA has reportedly announced that Earth will experience 15 consecutive days of complete darkness. The announcement claims that a rare planetary alignment will completely block sunlight across the entire planet.',
    sourceName: 'Demonstration Sample',
    sourceUrl: '',
  },
  {
    key: 'unverified',
    label: 'Unverified Claim (Demo)',
    headline: 'New Municipal Transit Fare Adjustment Proposed for Next Quarter',
    articleText:
      'Local commuters reported seeing draft notices discussing potential adjustments to municipal bus and metro pass pricing starting next quarter, though official transit authorities have not yet published a finalized schedule.',
    sourceName: 'Demonstration Sample',
    sourceUrl: '',
  },
];

const ANALYSIS_STAGES = [
  'Validating your news',
  'Preparing the article',
  'Running AI models',
  'Searching fact-check sources',
  'Finding related news',
  'Preparing your report',
];

export default function AnalyzeNewsPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const abortRef = useRef(null);

  const [mode, setMode] = useState(user?.preferences?.defaultAnalysisMode || 'simple');
  const [optionalOpen, setOptionalOpen] = useState(false);
  const [howItWorksOpen, setHowItWorksOpen] = useState(false);
  const [techFlowOpen, setTechFlowOpen] = useState(false);
  const [serverError, setServerError] = useState('');
  const [liveFeed, setLiveFeed] = useState([]);
  const [loadingFeed, setLoadingFeed] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: {
      headline: '',
      articleText: '',
      sourceUrl: '',
      sourceName: '',
      publicationDate: '',
      algorithm: user?.preferences?.defaultModel || 'ensemble',
      enableVerification: true,
      includeComparison: true,
    },
  });

  useEffect(() => {
    if (location.state) {
      if (location.state.headline) setValue('headline', location.state.headline);
      if (location.state.articleText) setValue('articleText', location.state.articleText);
      if (location.state.sourceName) setValue('sourceName', location.state.sourceName);
      if (location.state.sourceUrl) setValue('sourceUrl', location.state.sourceUrl);
    }
  }, [location.state, setValue]);

  const articleValue = watch('articleText') || '';
  const selectedAlgo = watch('algorithm') || 'ensemble';
  const wordCount = articleValue.trim() ? articleValue.trim().split(/\s+/).length : 0;

  const loadLiveHeadlines = async () => {
    setLoadingFeed(true);
    try {
      const res = await api.get('/verification/live-feed');
      const items = res.data?.data?.headlines || [];
      setLiveFeed(items);
      if (!items.length) {
        addToast('No live RSS headlines available right now (check internet).', 'info');
      }
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to fetch live headlines.'), 'error');
    } finally {
      setLoadingFeed(false);
    }
  };

  const handlePasteClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (!text.trim()) {
        addToast('Clipboard is empty.', 'info');
        return;
      }
      setValue('articleText', text.trim(), { shouldValidate: true });
      addToast('Pasted article text from clipboard.', 'success');
    } catch {
      addToast('Clipboard access was denied by browser. Please paste manually.', 'error');
    }
  };

  const applySample = (sample) => {
    setValue('headline', sample.headline);
    setValue('articleText', sample.articleText, { shouldValidate: true });
    setValue('sourceName', sample.sourceName);
    setValue('sourceUrl', sample.sourceUrl);
    setServerError('');
    addToast(`Loaded "${sample.label}" (Demonstration data only).`, 'info');
  };

  const selectLiveHeadline = (item) => {
    setValue('headline', item.title || '');
    setValue('articleText', item.summary ? `${item.title}. ${item.summary}` : item.title || '', {
      shouldValidate: true,
    });
    setValue('sourceName', item.publisher || '');
    setValue('sourceUrl', item.url || '');
    addToast('Loaded live headline into form.', 'info');
  };

  const cancelAnalysis = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      addToast('Analysis request cancelled.', 'info');
    }
  };

  const onSubmit = async (values) => {
    if (isSubmitting) return;
    setServerError('');
    const controller = new AbortController();
    abortRef.current = controller;

    // Simple Mode always uses recommended ensemble + external verification + comparison
    const payload =
      mode === 'simple'
        ? {
            ...values,
            algorithm: 'ensemble',
            enableVerification: true,
            includeComparison: true,
          }
        : values;

    try {
      const res = await api.post('/predictions/analyze', payload, {
        signal: controller.signal,
      });
      const created = res.data?.data;
      addToast('News analysis completed.', 'success');
      navigate(`/app/results/${created.id}`);
    } catch (err) {
      if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED') {
        setServerError('Analysis was cancelled before completion.');
        return;
      }
      const msg = getApiErrorMessage(err, 'Analysis failed.');
      setServerError(msg);
      addToast(msg, 'error');
    } finally {
      abortRef.current = null;
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <PageHeader
        title="Check a News Article"
        subtitle="Paste a news article below. VerifiAI will analyze its content and search for relevant evidence."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {/* Simple / Advanced Mode Toggle */}
            <div className="inline-flex rounded-lg border border-borderSubtle bg-white p-0.5 text-xs font-medium">
              <button
                type="button"
                onClick={() => setMode('simple')}
                className={`px-3 py-1.5 rounded-md transition-colors ${
                  mode === 'simple' ? 'bg-primary text-white' : 'text-textSecondary hover:text-navy'
                }`}
              >
                Simple Mode
              </button>
              <button
                type="button"
                onClick={() => setMode('advanced')}
                className={`px-3 py-1.5 rounded-md transition-colors inline-flex items-center gap-1 ${
                  mode === 'advanced' ? 'bg-primary text-white' : 'text-textSecondary hover:text-navy'
                }`}
              >
                <SlidersHorizontal className="w-3 h-3" /> Advanced Mode
              </button>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={loadLiveHeadlines}
              disabled={loadingFeed || isSubmitting}
              className="whitespace-nowrap shrink-0"
            >
              <Radio className="w-4 h-4 text-primary" />
              {loadingFeed ? 'Fetching Live...' : 'Fetch Live Headlines'}
            </Button>
          </div>
        }
      />

      {/* Guided Analysis Working Flow */}
      <Card className="overflow-hidden">
        <button
          type="button"
          onClick={() => setHowItWorksOpen(!howItWorksOpen)}
          aria-expanded={howItWorksOpen}
          className="w-full px-5 py-3.5 flex items-center justify-between text-left hover:bg-slate-50 transition-colors"
        >
          <div className="flex items-center gap-2 text-sm font-semibold text-navy">
            <Info className="w-4 h-4 text-primary" />
            <span>How does news analysis work?</span>
          </div>
          {howItWorksOpen ? (
            <ChevronUp className="w-4 h-4 text-textSecondary" />
          ) : (
            <ChevronDown className="w-4 h-4 text-textSecondary" />
          )}
        </button>
        {howItWorksOpen && (
          <div className="px-5 pb-4 pt-3 border-t border-borderSubtle space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs">
              {[
                '1. Enter News',
                '2. AI Processes the Text',
                '3. AI Models Analyze Patterns',
                '4. Search for External Evidence',
                '5. Understand Your Result',
              ].map((s) => (
                <div key={s} className="p-2.5 rounded-lg bg-canvas border border-borderSubtle font-medium text-navy">
                  {s}
                </div>
              ))}
            </div>
            <div>
              <button
                type="button"
                onClick={() => setTechFlowOpen(!techFlowOpen)}
                className="text-xs font-medium text-primary hover:underline"
              >
                {techFlowOpen ? 'Hide' : 'Show'} technical pipeline
              </button>
              {techFlowOpen && (
                <p className="mt-1.5 text-xs text-textSecondary">
                  Raw Text → NLP Preprocessing → TF-IDF Features → ML Classification → Evidence
                  Retrieval → Assessment Report
                </p>
              )}
            </div>
          </div>
        )}
      </Card>

      {liveFeed.length > 0 && (
        <Card className="p-4 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
            Live Real-Time Headlines (Click to Load & Analyze)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {liveFeed.map((item, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => selectLiveHeadline(item)}
                className="text-left p-3 rounded-lg border border-borderSubtle hover:border-primary hover:bg-blue-50/40 transition-colors"
              >
                <div className="text-xs font-medium text-navy line-clamp-2">{item.title}</div>
                <div className="text-[11px] text-textSecondary mt-0.5">{item.publisher}</div>
              </button>
            ))}
          </div>
        </Card>
      )}

      {/* Intelligent Loading Experience */}
      {isSubmitting && (
        <Card className="p-6 border-blue-300 bg-blue-50/40 space-y-4" role="status" aria-live="polite">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <Loader2 className="w-5 h-5 text-primary animate-spin shrink-0" />
              <div>
                <h2 className="text-base font-semibold text-navy">
                  Analyzing Your News & Searching Evidence...
                </h2>
                <p className="text-xs text-textSecondary">
                  Indeterminate backend pipeline active. Stages complete sequentially on the server.
                </p>
              </div>
            </div>
            <Button size="sm" variant="secondary" onClick={cancelAnalysis}>
              <XCircle className="w-4 h-4 text-danger" /> Cancel
            </Button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
            {ANALYSIS_STAGES.map((stage, i) => (
              <div
                key={stage}
                className="p-2.5 rounded-lg bg-white border border-borderSubtle flex items-center gap-2 text-textSecondary"
              >
                <span className="w-5 h-5 rounded-full bg-blue-50 text-primary font-semibold flex items-center justify-center text-[11px] shrink-0">
                  {i + 1}
                </span>
                <span className="truncate">{stage}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="p-6">
        {serverError && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-danger">
            {serverError}
          </div>
        )}

        {/* Demonstration Sample Controls */}
        <div className="mb-6 pb-4 border-b border-borderSubtle flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs font-semibold text-navy">
              Load Sample News (Demonstration Data Only)
            </div>
            <div className="text-[11px] text-textSecondary">
              Sample inputs are for demonstration only and do not represent live verification data.
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {DEMO_SAMPLES.map((sample) => (
              <Button
                key={sample.key}
                type="button"
                size="sm"
                variant="secondary"
                disabled={isSubmitting}
                onClick={() => applySample(sample)}
              >
                {sample.label}
              </Button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
          <div>
            <label htmlFor="headline" className="block text-sm font-medium text-navy mb-1">
              News Headline <span className="text-xs font-normal text-textSecondary">(Optional)</span>
            </label>
            <input
              id="headline"
              type="text"
              disabled={isSubmitting}
              placeholder="Enter the headline of the news article."
              {...register('headline')}
              className="w-full px-3.5 py-2.5 rounded-lg border border-borderSubtle text-sm"
            />
          </div>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
              <label htmlFor="articleText" className="block text-sm font-medium text-navy">
                News Content <span className="text-danger">* Required</span>
              </label>
              <div className="flex items-center gap-3">
                <span className="text-xs text-textSecondary">
                  {wordCount} words • {articleValue.length} chars
                </span>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={isSubmitting}
                  onClick={handlePasteClipboard}
                >
                  <ClipboardPaste className="w-3.5 h-3.5" /> Paste
                </Button>
              </div>
            </div>
            <textarea
              id="articleText"
              rows={8}
              disabled={isSubmitting}
              placeholder="Paste the news article or the statement you want to check."
              {...register('articleText', {
                required: 'Article content is required.',
                minLength: { value: 15, message: 'Minimum 15 characters required.' },
              })}
              className="w-full px-3.5 py-2.5 rounded-lg border border-borderSubtle text-sm"
            />
            <p className="text-[11px] text-textSecondary mt-1">
              Minimum 15 characters in English. Longer articles provide more reliable statistical
              signals.
            </p>
            {errors.articleText && (
              <p className="text-xs text-danger mt-1">{errors.articleText.message}</p>
            )}
          </div>

          {/* Expandable Optional Source Information */}
          <div className="border border-borderSubtle rounded-xl overflow-hidden">
            <button
              type="button"
              onClick={() => setOptionalOpen(!optionalOpen)}
              className="w-full px-4 py-3 bg-canvas flex items-center justify-between text-xs font-semibold text-navy hover:bg-slate-100"
            >
              <span>Optional Source Information (Source URL, Name, Publication Date)</span>
              {optionalOpen ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
            {optionalOpen && (
              <div className="p-4 grid grid-cols-1 md:grid-cols-3 gap-4 border-t border-borderSubtle">
                <div>
                  <label htmlFor="sourceUrl" className="block text-xs font-medium text-textSecondary mb-1">
                    Source URL (Optional Metadata)
                  </label>
                  <input
                    id="sourceUrl"
                    type="url"
                    disabled={isSubmitting}
                    placeholder="https://example.com/article"
                    {...register('sourceUrl')}
                    className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
                  />
                </div>
                {mode === 'advanced' && (
                  <>
                    <div>
                      <label htmlFor="sourceName" className="block text-xs font-medium text-textSecondary mb-1">
                        Source Name (Optional)
                      </label>
                      <input
                        id="sourceName"
                        type="text"
                        disabled={isSubmitting}
                        placeholder="e.g. Reuters"
                        {...register('sourceName')}
                        className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
                      />
                    </div>
                    <div>
                      <label htmlFor="publicationDate" className="block text-xs font-medium text-textSecondary mb-1">
                        Publication Date (Optional)
                      </label>
                      <input
                        id="publicationDate"
                        type="date"
                        disabled={isSubmitting}
                        {...register('publicationDate')}
                        className="w-full px-3 py-2 rounded-lg border border-borderSubtle text-sm"
                      />
                    </div>
                  </>
                )}
              </div>
            )}
          </div>

          {/* Advanced Mode Controls */}
          {mode === 'advanced' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 pt-3 border-t border-borderSubtle">
              <div>
                <label htmlFor="algorithm" className="block text-sm font-medium text-navy mb-1">
                  ML Classification Algorithm
                </label>
                <select
                  id="algorithm"
                  disabled={isSubmitting}
                  {...register('algorithm')}
                  className="w-full px-3 py-2.5 rounded-lg border border-borderSubtle text-sm bg-white"
                >
                  <option value="best">Recommended Analysis (Best Validated Model)</option>
                  <option value="ensemble">Ensemble Majority Voting</option>
                  <option value="logistic_regression">Logistic Regression</option>
                  <option value="naive_bayes">Multinomial Naive Bayes</option>
                  <option value="passive_aggressive">Passive Aggressive Classifier</option>
                </select>
                <p className="text-xs text-textSecondary mt-1.5 leading-relaxed">
                  {ALGO_DESCRIPTIONS[selectedAlgo]}
                </p>
              </div>

              <div className="flex flex-col justify-center gap-3">
                <label className="inline-flex items-start gap-2.5 text-sm text-navy cursor-pointer">
                  <input
                    type="checkbox"
                    disabled={isSubmitting}
                    {...register('enableVerification')}
                    className="mt-1 rounded border-slate-300 text-primary"
                  />
                  <span>
                    <span className="font-medium block">Enable Real-Time Evidence Verification</span>
                    <span className="text-xs text-textSecondary">
                      Searches Google Fact Check Tools API & reputable RSS news feeds.
                    </span>
                  </span>
                </label>
                <label className="inline-flex items-start gap-2.5 text-sm text-navy cursor-pointer">
                  <input
                    type="checkbox"
                    disabled={isSubmitting}
                    {...register('includeComparison')}
                    className="mt-1 rounded border-slate-300 text-primary"
                  />
                  <span>
                    <span className="font-medium block">Compare All Trained Algorithms</span>
                    <span className="text-xs text-textSecondary">
                      Runs Logistic Regression, Multinomial Naive Bayes, and Passive Aggressive.
                    </span>
                  </span>
                </label>
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" size="lg" disabled={isSubmitting}>
                <SearchCheck className="w-4 h-4" />
                {isSubmitting ? 'Analyzing...' : 'Analyze News'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                disabled={isSubmitting}
                onClick={() => {
                  reset();
                  setServerError('');
                }}
              >
                <RotateCcw className="w-4 h-4" /> Clear Form
              </Button>
            </div>
            <span className="text-xs text-textSecondary">
              {mode === 'simple'
                ? 'Simple Mode automatically uses Ensemble Majority Voting & live evidence search.'
                : 'Advanced Mode enabled.'}
            </span>
          </div>
        </form>
      </Card>
    </div>
  );
}
