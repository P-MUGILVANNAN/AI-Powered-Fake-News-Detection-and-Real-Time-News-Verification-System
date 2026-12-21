import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldCheck,
  Cpu,
  Globe,
  BarChart3,
  FileText,
  Layers,
  ArrowRight,
  CheckCircle2,
  Scale,
  SearchCheck,
} from 'lucide-react';
import { APP_CONFIG } from '../../config/appConfig';
import api from '../../services/api';
import { Card } from '../../components/ui/Primitives';

export default function LandingPage() {
  const [perf, setPerf] = useState(null);

  useEffect(() => {
    api
      .get('/public/model-performance')
      .then((res) => setPerf(res.data?.data))
      .catch(() => setPerf({ available: false }));
  }, []);

  const features = [
    {
      icon: Cpu,
      title: 'Supervised ML Classification',
      desc: 'Compares Logistic Regression, Multinomial Naive Bayes, and Passive Aggressive Classifier on identical TF-IDF features.',
    },
    {
      icon: Layers,
      title: 'Reproducible NLP Pipeline',
      desc: 'HTML cleanup, Unicode normalization, URL stripping, negation preservation, and WordNet lemmatization.',
    },
    {
      icon: Globe,
      title: 'Real-Time Evidence Retrieval',
      desc: 'On-demand queries to Google Fact Check Tools API and reputable RSS feeds ranked via cosine similarity.',
    },
    {
      icon: BarChart3,
      title: 'Transparent Model Metrics',
      desc: 'Displays genuine validation and test split accuracy, precision, recall, F1-score, and confusion matrices.',
    },
    {
      icon: ShieldCheck,
      title: 'Responsible AI Framing',
      desc: 'Explicitly distinguishes statistical pattern predictions from independent factual verification.',
    },
    {
      icon: FileText,
      title: 'PDF & CSV Reporting',
      desc: 'Generates structured ReportLab PDF reports per analysis and sanitized CSV exports for history.',
    },
  ];

  const steps = [
    { num: '01', title: 'Enter news', desc: 'Paste a news headline or full English article.' },
    { num: '02', title: 'AI analyzes the content', desc: 'NLP preprocessing and trained ML models evaluate text patterns.' },
    { num: '03', title: 'The system searches for evidence', desc: 'On-demand queries search fact-check APIs and reputable news RSS.' },
    { num: '04', title: 'Understand the result', desc: 'Review a clear 3-layer summary with source links and next steps.' },
  ];

  return (
    <div>
      {/* Hero */}
      <section className="bg-navy text-white py-16 sm:py-24 border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-blue-500/15 text-blue-200 border border-blue-400/30 mb-5">
              <ShieldCheck className="w-3.5 h-3.5" />
              {APP_CONFIG.fullProductName}
            </span>
            <h1 className="text-3xl sm:text-5xl font-bold tracking-tight leading-tight">
              Know the facts before you share.
            </h1>
            <p className="mt-5 text-base sm:text-lg text-slate-300 leading-relaxed max-w-2xl">
              Analyze news articles, identify potential misinformation, and explore credible
              evidence using AI-powered news intelligence.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                to="/app/analyze"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-primary text-white font-medium hover:bg-blue-700 shadow-sm"
              >
                Analyze News <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#how-it-works"
                onClick={(e) => {
                  e.preventDefault();
                  document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-slate-800 text-slate-200 font-medium hover:bg-slate-700 border border-slate-700"
              >
                See How It Works
              </a>
            </div>
          </div>

          {/* Architecture Preview Card */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl bg-slate-800/80 border border-slate-700 p-6 space-y-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-blue-300">
                Verification Architecture
              </div>
              <div className="space-y-3 text-sm">
                <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-700 flex items-start gap-3">
                  <Layers className="w-5 h-5 text-blue-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">1. Offline NLP + ML Engine</div>
                    <div className="text-xs text-slate-400 mt-0.5">
                      TF-IDF (1-2 grams) + Logistic Regression, Naive Bayes & Passive Aggressive
                    </div>
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-700 flex items-start gap-3">
                  <SearchCheck className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">2. On-Demand Evidence Retrieval</div>
                    <div className="text-xs text-slate-400 mt-0.5">
                      Google Fact Check Tools API + Approved HTTPS RSS Feeds
                    </div>
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-700 flex items-start gap-3">
                  <Scale className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">3. Transparent Decision Support</div>
                    <div className="text-xs text-slate-400 mt-0.5">
                      Uncertainty band (40%–60%) & clear separation of ML vs. factual evidence
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="py-16 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mb-10">
          <h2 className="text-2xl font-bold text-navy tracking-tight">Core Platform Capabilities</h2>
          <p className="mt-2 text-textSecondary">
            Built with Scikit-learn, NLTK, Flask, MongoDB, and React for transparent news analysis.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {features.map((f) => {
            const Icon = f.icon;
            return (
              <Card key={f.title} className="p-6 hover:border-slate-300 transition-colors">
                <div className="w-10 h-10 rounded-lg bg-blue-50 text-primary flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-navy">{f.title}</h3>
                <p className="mt-2 text-sm text-textSecondary leading-relaxed">{f.desc}</p>
              </Card>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-16 bg-white border-y border-borderSubtle scroll-mt-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <h2 className="text-2xl font-bold text-navy tracking-tight mb-8">How VerifiAI Works</h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            {steps.map((step) => (
              <div
                key={step.num}
                className="p-5 rounded-xl border border-borderSubtle bg-canvas flex flex-col justify-between"
              >
                <div>
                  <div className="text-xs font-bold text-primary mb-2">STEP {step.num}</div>
                  <h3 className="text-sm font-semibold text-navy">{step.title}</h3>
                  <p className="text-xs text-textSecondary mt-1.5 leading-relaxed">{step.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Trust and Transparency */}
      <section className="py-12 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <Card className="p-6 sm:p-8 bg-slate-50 border-slate-200">
          <h2 className="text-xl font-bold text-navy">Trust & Transparency</h2>
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs text-textSecondary leading-relaxed">
            <div>
              <strong className="text-navy block mb-1">Statistical Assessments</strong>
              AI predictions reflect learned language patterns, not absolute factual proof.
            </div>
            <div>
              <strong className="text-navy block mb-1">Evidence Varies</strong>
              External fact-check availability depends on whether a claim has been reviewed.
            </div>
            <div>
              <strong className="text-navy block mb-1">No Truth Guarantee</strong>
              The platform assists human judgment and does not guarantee factual accuracy.
            </div>
            <div>
              <strong className="text-navy block mb-1">Review Original Sources</strong>
              Always open retrieved source links and verify publication context before sharing.
            </div>
          </div>
        </Card>
      </section>

      {/* Model Performance Preview */}
      <section className="py-16 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
          <div>
            <h2 className="text-2xl font-bold text-navy tracking-tight">Live Model Evaluation</h2>
            <p className="text-sm text-textSecondary mt-1">
              Genuine test-split metrics from the active trained model version.
            </p>
          </div>
          <Link to="/model-performance" className="text-sm font-medium text-primary hover:underline">
            View Full Metrics →
          </Link>
        </div>

        {!perf?.available ? (
          <Card className="p-6 bg-slate-50">
            <p className="text-sm text-textSecondary">
              Trained models are not yet available in this environment. Place{' '}
              <code className="text-navy font-medium">Fake.csv</code> and{' '}
              <code className="text-navy font-medium">True.csv</code> in{' '}
              <code className="text-navy font-medium">backend/datasets/</code> and run{' '}
              <code className="text-navy font-medium">python -m ml.train_model</code>.
            </p>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {Object.values(perf.metrics || {}).map((m) => (
              <Card key={m.algorithm} className="p-6">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-navy">{m.displayName}</h3>
                  {perf.activeAlgorithm === m.algorithm && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-blue-50 text-xs font-medium text-primary">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Active
                    </span>
                  )}
                </div>
                <div className="mt-4 space-y-3 text-sm">
                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-textSecondary">Test Accuracy</span>
                      <span className="font-semibold text-navy">
                        {(m.test.accuracy * 100).toFixed(2)}%
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className="h-full bg-primary rounded-full"
                        style={{ width: `${(m.test.accuracy * 100).toFixed(1)}%` }}
                      />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-textSecondary">Test Macro F1</span>
                      <span className="font-semibold text-navy">
                        {(m.test.macroF1Score * 100).toFixed(2)}%
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className="h-full bg-indigoAccent rounded-full"
                        style={{ width: `${(m.test.macroF1Score * 100).toFixed(1)}%` }}
                      />
                    </div>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
