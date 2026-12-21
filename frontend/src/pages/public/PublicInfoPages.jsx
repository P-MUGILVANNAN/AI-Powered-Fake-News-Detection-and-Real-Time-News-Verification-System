import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { APP_CONFIG } from '../../config/appConfig';
import api from '../../services/api';
import { Card, LoadingSkeleton, PageHeader } from '../../components/ui/Primitives';
import { SimpleBarChart } from '../../components/charts/AnalyticsCharts';

export function FeaturesPage() {
  const items = [
    {
      title: 'Multi-Algorithm Fake News Classification',
      desc: 'Compare Logistic Regression, Multinomial Naive Bayes, and Passive Aggressive Classifier on the same preprocessed text.',
    },
    {
      title: 'Negation-Aware NLP Preprocessing',
      desc: 'Cleans HTML, normalizes Unicode, removes URLs, preserves negation words, and applies WordNet lemmatization with TF-IDF unigrams and bigrams.',
    },
    {
      title: 'Real-Time Evidence Retrieval',
      desc: 'On-demand queries to Google Fact Check Tools API (when configured) and reputable news RSS feeds, deduplicated and ranked with cosine similarity.',
    },
    {
      title: 'Offline Core ML Prediction',
      desc: 'Once trained and saved via Joblib, core ML classification runs locally without requiring external APIs or GPUs.',
    },
    {
      title: 'Exportable PDF & CSV Reports',
      desc: 'Download ReportLab PDF reports per analysis or export full prediction history in CSV format.',
    },
    {
      title: 'Role-Based Admin Governance',
      desc: 'Manage users, model versions, dataset metadata, RSS verification sources, feedback, and audit logs.',
    },
  ];
  return (
    <div className="max-w-6xl mx-auto px-4 py-12">
      <PageHeader title="Platform Features" subtitle={APP_CONFIG.academicTitle} />
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {items.map((item) => (
          <Card key={item.title} className="p-6">
            <h2 className="font-semibold text-navy text-lg">{item.title}</h2>
            <p className="mt-2 text-sm text-textSecondary leading-relaxed">{item.desc}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function HowItWorksPage() {
  const stages = [
    {
      step: '1. Input & Language Validation',
      detail: 'Users submit a news headline, article text, optional source metadata, and choose an ML classifier.',
    },
    {
      step: '2. NLP Preprocessing & TF-IDF',
      detail: 'The identical training/inference pipeline cleans HTML, preserves negation, lemmatizes tokens, and extracts TF-IDF unigram/bigram features.',
    },
    {
      step: '3. Supervised ML Prediction',
      detail: 'The selected Joblib pipeline classifies the text as Likely Real, Potentially Fake, or Uncertain (40%–60% probability band).',
    },
    {
      step: '4. Real-Time Evidence Retrieval',
      detail: 'If enabled, VerifiAI queries Google Fact Check Tools API and approved HTTPS RSS feeds, deduplicates results, and ranks them by TF-IDF cosine similarity.',
    },
    {
      step: '5. Transparent Reporting',
      detail: 'Results clearly separate ML pattern signals from external fact-check evidence and can be bookmarked or exported to PDF.',
    },
  ];
  return (
    <div className="max-w-4xl mx-auto px-4 py-12">
      <PageHeader title="How VerifiAI Works" subtitle="End-to-end NLP, ML, and verification workflow" />
      <div className="space-y-4">
        {stages.map((s) => (
          <Card key={s.step} className="p-6">
            <h2 className="font-semibold text-navy">{s.step}</h2>
            <p className="mt-1.5 text-sm text-textSecondary">{s.detail}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function PublicModelPerformancePage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/public/model-performance')
      .then((res) => setData(res.data?.data))
      .catch(() => setData({ available: false }))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto px-4 py-12">
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  const metricsList = data?.available ? Object.values(data.metrics || {}) : [];
  const chartData = metricsList.map((m) => ({
    name: m.displayName,
    accuracy: Number((m.test.accuracy * 100).toFixed(2)),
    f1: Number((m.test.macroF1Score * 100).toFixed(2)),
  }));

  return (
    <div className="max-w-6xl mx-auto px-4 py-12">
      <PageHeader
        title="Model Performance"
        subtitle="Genuine evaluation metrics measured on the held-out test split"
      />
      {!data?.available ? (
        <Card className="p-8">
          <h2 className="font-semibold text-navy">Models Not Trained Yet</h2>
          <p className="text-sm text-textSecondary mt-2">
            {data?.message || 'Train the models locally using python -m ml.train_model.'}
          </p>
        </Card>
      ) : (
        <div className="space-y-6">
          <Card className="p-6">
            <h2 className="font-semibold text-navy mb-4">
              Test Accuracy (%) — Version {data.version}
            </h2>
            <SimpleBarChart data={chartData} dataKey="accuracy" nameKey="name" />
          </Card>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {metricsList.map((m) => (
              <Card key={m.algorithm} className="p-6">
                <h3 className="font-semibold text-navy">{m.displayName}</h3>
                <dl className="mt-4 space-y-2 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-textSecondary">Test Accuracy</dt>
                    <dd className="font-medium">{(m.test.accuracy * 100).toFixed(2)}%</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-textSecondary">Precision</dt>
                    <dd className="font-medium">{(m.test.precision * 100).toFixed(2)}%</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-textSecondary">Recall</dt>
                    <dd className="font-medium">{(m.test.recall * 100).toFixed(2)}%</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-textSecondary">Macro F1</dt>
                    <dd className="font-medium">{(m.test.macroF1Score * 100).toFixed(2)}%</dd>
                  </div>
                </dl>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function AboutPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 py-12 space-y-6">
      <PageHeader title="About VerifiAI" subtitle={APP_CONFIG.academicTitle} />
      <Card className="p-6 space-y-4 text-sm text-textSecondary leading-relaxed">
        <div>
          <h2 className="font-semibold text-navy text-base">Problem Statement</h2>
          <p className="mt-1">
            Rapid spread of misinformation on digital platforms makes manual fact-checking slow and
            inconsistent. Automated classifiers alone can mislabel satire or shifting news topics,
            requiring an integrated approach combining NLP classification with live evidence retrieval.
          </p>
        </div>
        <div>
          <h2 className="font-semibold text-navy text-base">Project Objectives</h2>
          <p className="mt-1">
            Train and compare three supervised ML classifiers on labeled news data, provide
            explainable NLP term signals, retrieve and rank external fact-check and RSS evidence,
            and deliver a secure full-stack platform with reporting and administrative governance.
          </p>
        </div>
        <div>
          <h2 className="font-semibold text-navy text-base">Technologies Used</h2>
          <p className="mt-1">
            React, Vite, Tailwind CSS, Recharts, Python, Flask, MongoDB, Scikit-learn, NLTK, Joblib,
            ReportLab, Google Fact Check Tools API, and RSS (Feedparser).
          </p>
        </div>
        <div>
          <h2 className="font-semibold text-navy text-base">Limitations</h2>
          <p className="mt-1">
            Current ML models are trained on English-language ISOT political/world news (2015–2018)
            and reflect linguistic patterns rather than independent factual truth.
          </p>
        </div>
      </Card>
    </div>
  );
}

export function PrivacyPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 py-12">
      <PageHeader title="Privacy Policy" subtitle="Data handling and user privacy" />
      <Card className="p-6 text-sm text-textSecondary space-y-3 leading-relaxed">
        <p>
          VerifiAI stores only essential account information (name, email, hashed password, and
          preferences) and user-initiated analysis records in MongoDB.
        </p>
        <p>
          User-submitted news articles are not automatically used to retrain machine learning
          models. Users may delete their own analysis records at any time from Prediction History.
        </p>
      </Card>
    </div>
  );
}

export function TermsPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 py-12">
      <PageHeader title="Terms of Use" subtitle="Responsible use of AI predictions" />
      <Card className="p-6 text-sm text-textSecondary space-y-3 leading-relaxed">
        <p>
          VerifiAI is an academic decision-support tool. Machine learning outputs indicate
          statistical text patterns and do not constitute legal, journalistic, or factual proof.
        </p>
        <p>
          Users are responsible for reviewing original fact-check sources and reputable news
          publications before sharing or acting on any claim.
        </p>
      </Card>
    </div>
  );
}

export function UnauthorizedPage() {
  return (
    <div className="max-w-md mx-auto px-4 py-20 text-center">
      <Card className="p-8">
        <h1 className="text-2xl font-bold text-navy">403 — Unauthorized</h1>
        <p className="text-sm text-textSecondary mt-2">
          You do not have permission to access this page.
        </p>
        <Link to="/" className="inline-block mt-5 text-sm font-medium text-primary hover:underline">
          Return Home
        </Link>
      </Card>
    </div>
  );
}

export function NotFoundPage() {
  return (
    <div className="max-w-md mx-auto px-4 py-20 text-center">
      <Card className="p-8">
        <h1 className="text-2xl font-bold text-navy">404 — Page Not Found</h1>
        <p className="text-sm text-textSecondary mt-2">
          The page you requested could not be found.
        </p>
        <Link to="/" className="inline-block mt-5 text-sm font-medium text-primary hover:underline">
          Return Home
        </Link>
      </Card>
    </div>
  );
}

export function FaqPage() {
  const faqs = [
    {
      q: 'Does VerifiAI prove whether a news article is 100% true or false?',
      a: 'No. Machine Learning models detect statistical language patterns from historical training data, while Real-Time Verification searches external fact-checks and reputable RSS feeds. Always review original sources before sharing.',
    },
    {
      q: 'What is the difference between AI Prediction and Evidence Verification?',
      a: 'AI Prediction evaluates writing style and word patterns using trained Scikit-learn classifiers. Evidence Verification searches Google Fact Check Tools API and reputable news feeds for external reporting.',
    },
    {
      q: 'What does it mean if zero fact-check records are found?',
      a: 'Zero matching fact-check records simply means no indexed fact-checker has published a review for that specific query. It does not mean the claim is true or false.',
    },
    {
      q: 'Why does Passive Aggressive Classifier not show a probability percentage?',
      a: 'Passive Aggressive is a margin-based linear classifier without native probability calibration, so VerifiAI shows its signed decision margin instead of fabricating a percentage.',
    },
    {
      q: 'What should I do when AI models disagree (e.g., 2 Real vs 1 Fake)?',
      a: 'Use Ensemble Majority Voting or review the minority disagreement notice, inspect the retrieved external evidence links, and verify the original source.',
    },
    {
      q: 'Does Tamil interface localization mean Tamil news is classified?',
      a: 'No. Interface localization translates UI labels only. Current ML models are trained and validated on English-language news.',
    },
  ];
  return (
    <div className="max-w-4xl mx-auto px-4 py-12 space-y-6">
      <PageHeader
        title="Frequently Asked Questions"
        subtitle="Simple answers about how VerifiAI works and how to interpret results"
      />
      <div className="space-y-4">
        {faqs.map((item) => (
          <Card key={item.q} className="p-6">
            <h2 className="font-semibold text-navy text-base">{item.q}</h2>
            <p className="mt-2 text-sm text-textSecondary leading-relaxed">{item.a}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
