import React, { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { Card, PageHeader } from '../../components/ui/Primitives';

const HELP_TOPICS = [
  {
    q: 'What is fake news?',
    a: 'False, fabricated, or intentionally misleading stories presented as news to deceive readers.',
    adv: 'Often characterized by sensational headlines, missing verifiable sources, or manipulated context.',
  },
  {
    q: 'What does AI news analysis mean?',
    a: 'Automated evaluation of writing patterns using trained statistical models to flag potential misinformation.',
    adv: 'Operates on lexical and n-gram distributions rather than real-world database fact lookup.',
  },
  {
    q: 'What is Machine Learning & NLP?',
    a: 'Natural Language Processing (NLP) cleans and converts text into numbers; Machine Learning learns patterns from labeled examples.',
    adv: 'VerifiAI uses NLTK lemmatization (with negation preservation) and Scikit-learn supervised classifiers.',
  },
  {
    q: 'What is TF-IDF?',
    a: 'A technique that measures how important a word or two-word phrase is in an article compared to the training dataset.',
    adv: 'Configured with word unigrams + bigrams, sublinear TF scaling, L2 normalization, min_df=2, max_df=0.95.',
  },
  {
    q: 'How do Logistic Regression, Naive Bayes & Passive Aggressive work?',
    a: 'Three complementary text classifiers: Logistic Regression and Naive Bayes estimate probabilities, while Passive Aggressive uses a linear margin.',
    adv: 'Logistic Regression uses log-odds weights; Multinomial NB uses Bayes theorem over token counts; Passive Aggressive updates a separating hyperplane without calibrated probabilities.',
  },
  {
    q: 'What is Ensemble Voting & Model Agreement?',
    a: 'Ensemble Majority Voting combines all three models (e.g., 2 of 3 models agree) to give a clearer consensus while disclosing any minority disagreement.',
    adv: 'Hard voting selects the strict majority class; ties are reported as Conflicting Predictions.',
  },
  {
    q: 'What is Model Probability?',
    a: 'How strongly a probabilistic model (Logistic Regression or Naive Bayes) leans toward Fake or Real based on its training data.',
    adv: 'Predictions between 40% and 60% are flagged as Uncertain.',
  },
  {
    q: 'What is Real-Time Verification & Search Relevance?',
    a: 'On-demand search of Google Fact Check Tools API and reputable RSS feeds. Search relevance shows how closely an article matches your query—not whether it is true.',
    adv: 'Combines TF-IDF cosine similarity with named-entity, date, and numeric overlap.',
  },
  {
    q: 'Why can AI make mistakes & why might real news be unverified?',
    a: 'AI models learn from historical 2015–2018 news and may misclassify new topics; breaking real news may not yet have published fact-check reviews.',
    adv: 'Domain shift, satire, and newly coined terminology are key limitations of static training corpora.',
  },
  {
    q: 'What should users do when models disagree?',
    a: 'Review the minority disagreement warning, open the retrieved external evidence links, and check reputable primary sources before sharing.',
    adv: 'Consult the Technical Analysis tab to inspect individual probabilities, margins, and influential TF-IDF features.',
  },
];

export default function HelpCenterPage() {
  const [showAdvanced, setShowAdvanced] = useState(false);

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <PageHeader
        title="Help Center & AI Guide"
        subtitle="Plain-language explanations of how VerifiAI analyzes news and verifies evidence"
        actions={
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-borderSubtle bg-white text-xs font-medium text-navy hover:bg-slate-50"
          >
            {showAdvanced ? 'Hide' : 'Show'} Academic Reviewer Notes
            {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          </button>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {HELP_TOPICS.map((t) => (
          <Card key={t.q} className="p-5 space-y-2">
            <h2 className="font-semibold text-navy text-base">{t.q}</h2>
            <p className="text-sm text-textSecondary leading-relaxed">{t.a}</p>
            {showAdvanced && (
              <p className="text-xs text-primary bg-blue-50/50 border border-blue-100 rounded-lg p-2.5 mt-2">
                <strong>Technical Note:</strong> {t.adv}
              </p>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
