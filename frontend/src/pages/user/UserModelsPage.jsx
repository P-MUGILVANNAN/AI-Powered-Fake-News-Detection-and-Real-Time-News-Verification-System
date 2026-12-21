import React, { useEffect, useState } from 'react';
import { FileDown, Info } from 'lucide-react';
import api, { downloadAuthenticatedFile, getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { Button, Card, ErrorState, LoadingSkeleton, PageHeader } from '../../components/ui/Primitives';
import { SimpleBarChart } from '../../components/charts/AnalyticsCharts';

const METRIC_TOOLTIPS = {
  accuracy: 'Percentage of total test articles classified correctly.',
  precision: 'Of articles predicted as Real, how many were actually Real.',
  recall: 'Of all actual Real articles, how many were correctly detected.',
  macroF1: 'Balanced F1 average across both Fake and Real classes (used for model selection).',
};

export default function UserModelsPage() {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadMetrics = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/models/metrics');
      setData(res.data?.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load model metrics.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMetrics();
  }, []);

  if (loading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error} onRetry={loadMetrics} />;

  const metricsList = data?.available ? Object.values(data.metrics || {}) : [];
  const accuracyChart = metricsList.map((m) => ({
    name: m.displayName,
    count: Number((m.test.accuracy * 100).toFixed(2)),
  }));
  const f1Chart = metricsList.map((m) => ({
    name: m.displayName,
    count: Number((m.test.macroF1Score * 100).toFixed(2)),
  }));
  const firstTestSamples = metricsList[0]?.test?.sampleCount;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <PageHeader
        title="Model Performance Dashboard"
        subtitle="Genuine evaluation metrics measured on the held-out test split from the ISOT dataset"
        actions={
          data?.available && (
            <Button
              variant="secondary"
              size="sm"
              onClick={async () => {
                try {
                  await downloadAuthenticatedFile('/reports/models/csv', 'verifiai-model-metrics.csv');
                } catch (err) {
                  addToast(getApiErrorMessage(err, 'Failed to export metrics CSV.'), 'error');
                }
              }}
            >
              <FileDown className="w-4 h-4" /> Export Metrics CSV
            </Button>
          )
        }
      />

      {!data?.available ? (
        <Card className="p-8">
          <h2 className="font-semibold text-navy">No Trained Models Available</h2>
          <p className="text-sm text-textSecondary mt-2">
            Place <code>Fake.csv</code> and <code>True.csv</code> inside{' '}
            <code>backend/datasets/</code> and run <code>python -m ml.train_model</code>.
          </p>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="text-xs text-textSecondary">Active Version</div>
              <div className="text-lg font-semibold text-navy mt-1">{data.version}</div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-textSecondary">Selected Best Classifier</div>
              <div className="text-lg font-semibold text-navy mt-1">{data.activeAlgorithm}</div>
              <div className="text-[11px] text-textSecondary mt-0.5">
                Criteria: Highest Validation Macro F1
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-textSecondary">Held-Out Test Samples</div>
              <div className="text-lg font-semibold text-navy mt-1">
                {firstTestSamples ?? 'N/A'} articles (15% split)
              </div>
            </Card>
            <Card className="p-5">
              <div className="text-xs text-textSecondary">Last Training Date</div>
              <div className="text-lg font-semibold text-navy mt-1">
                {data.trainedAt ? new Date(data.trainedAt).toLocaleDateString() : 'N/A'}
              </div>
            </Card>
          </div>

          <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2.5">
            <Info className="w-4 h-4 text-warning shrink-0 mt-0.5" />
            <span>
              <strong>Evaluation Limitation:</strong> Metrics below are measured on the held-out
              ISOT test split (never training accuracy). High accuracy on historical 2015–2018
              datasets does not guarantee identical accuracy on new real-world claims or emerging
              topics.
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-5">
              <h2 className="font-semibold text-navy mb-3">Test Accuracy (%)</h2>
              <SimpleBarChart data={accuracyChart} />
            </Card>
            <Card className="p-5">
              <h2 className="font-semibold text-navy mb-3">Test Macro F1-Score (%)</h2>
              <SimpleBarChart data={f1Chart} />
            </Card>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {metricsList.map((m) => {
              const cm = m.test?.confusionMatrix?.matrix || [
                [0, 0],
                [0, 0],
              ];
              const isSelected = m.algorithm === data.activeAlgorithm;
              return (
                <Card
                  key={m.algorithm}
                  className={`p-5 space-y-4 ${isSelected ? 'border-primary' : ''}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-semibold text-navy">{m.displayName}</h3>
                      <p className="text-xs text-textSecondary">
                        Train: {m.trainingDurationSec}s • Latency: {m.test.avgPredictionLatencyMs}{' '}
                        ms/article
                      </p>
                    </div>
                    {isSelected && (
                      <span className="px-2 py-0.5 rounded-full bg-blue-100 text-primary text-[10px] font-semibold">
                        Selected
                      </span>
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="p-2 rounded bg-canvas" title={METRIC_TOOLTIPS.accuracy}>
                      <span className="text-textSecondary cursor-help">Accuracy:</span>{' '}
                      <strong>{(m.test.accuracy * 100).toFixed(2)}%</strong>
                    </div>
                    <div className="p-2 rounded bg-canvas" title={METRIC_TOOLTIPS.precision}>
                      <span className="text-textSecondary cursor-help">Precision:</span>{' '}
                      <strong>{(m.test.precision * 100).toFixed(2)}%</strong>
                    </div>
                    <div className="p-2 rounded bg-canvas" title={METRIC_TOOLTIPS.recall}>
                      <span className="text-textSecondary cursor-help">Recall:</span>{' '}
                      <strong>{(m.test.recall * 100).toFixed(2)}%</strong>
                    </div>
                    <div className="p-2 rounded bg-canvas" title={METRIC_TOOLTIPS.macroF1}>
                      <span className="text-textSecondary cursor-help">Macro F1:</span>{' '}
                      <strong>{(m.test.macroF1Score * 100).toFixed(2)}%</strong>
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-textSecondary mb-1.5">
                      Test Confusion Matrix (Rows: Actual, Cols: Pred)
                    </div>
                    <table className="w-full text-xs border border-borderSubtle text-center">
                      <thead className="bg-slate-50">
                        <tr>
                          <th className="p-1.5 border border-borderSubtle">Actual \ Pred</th>
                          <th className="p-1.5 border border-borderSubtle">Fake</th>
                          <th className="p-1.5 border border-borderSubtle">Real</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <td className="p-1.5 border border-borderSubtle font-medium">Fake</td>
                          <td className="p-1.5 border border-borderSubtle">{cm[0][0]}</td>
                          <td className="p-1.5 border border-borderSubtle">{cm[0][1]}</td>
                        </tr>
                        <tr>
                          <td className="p-1.5 border border-borderSubtle font-medium">Real</td>
                          <td className="p-1.5 border border-borderSubtle">{cm[1][0]}</td>
                          <td className="p-1.5 border border-borderSubtle">{cm[1][1]}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </Card>
              );
            })}
          </div>
        </>
      )}

      {/* Algorithm Information Panel */}
      <Card className="p-6 space-y-4">
        <h2 className="font-semibold text-navy text-lg">Algorithm & Evaluation Reference</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs text-textSecondary leading-relaxed">
          <div className="p-4 rounded-lg bg-canvas border border-borderSubtle">
            <h3 className="font-semibold text-navy text-sm mb-1">Logistic Regression</h3>
            <p>
              Linear classifier modeling class log-odds over TF-IDF features. Outputs calibrated
              probabilities and interpretable feature weights.
            </p>
          </div>
          <div className="p-4 rounded-lg bg-canvas border border-borderSubtle">
            <h3 className="font-semibold text-navy text-sm mb-1">Multinomial Naive Bayes</h3>
            <p>
              Probabilistic Bayes-theorem classifier assuming conditional independence of TF-IDF
              unigrams/bigrams. Fast baseline for high-dimensional text.
            </p>
          </div>
          <div className="p-4 rounded-lg bg-canvas border border-borderSubtle">
            <h3 className="font-semibold text-navy text-sm mb-1">Passive Aggressive Classifier</h3>
            <p>
              Margin-based online linear classifier. Intentionally omits probability percentages
              because uncalibrated margins are not probabilities.
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
