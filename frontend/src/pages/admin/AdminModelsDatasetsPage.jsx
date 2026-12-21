import React, { useEffect, useState } from 'react';
import { CheckCircle2, RotateCcw, Terminal } from 'lucide-react';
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

export function AdminModelsPage() {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/admin/models');
      setData(res.data?.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load model versions.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const activateModel = async (id) => {
    try {
      await api.post(`/admin/models/${id}/activate`);
      addToast('Model activated and logged.', 'success');
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Activation failed.'), 'error');
    }
  };

  const rollbackModel = async (id) => {
    try {
      await api.post(`/admin/models/${id}/rollback`);
      addToast('Rolled back to selected model version.', 'info');
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Rollback failed.'), 'error');
    }
  };

  if (loading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const models = data?.models || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Model Version Management"
        subtitle="Activate or roll back locally trained Joblib pipelines"
      />

      <Card className="p-4 bg-slate-900 text-slate-100 flex items-center gap-3 text-xs">
        <Terminal className="w-4 h-4 text-blue-400 shrink-0" />
        <span>
          Controlled CLI Training Command:{' '}
          <code className="text-blue-300 font-semibold">
            {data?.trainCommand || 'python -m ml.train_model'}
          </code>
        </span>
      </Card>

      {models.length === 0 ? (
        <EmptyState
          title="No trained model versions found"
          description="Run python -m ml.train_model in backend/ after placing Fake.csv and True.csv in backend/datasets/."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-4 py-3">Version</th>
                  <th className="px-4 py-3">Algorithm</th>
                  <th className="px-4 py-3">Test Acc</th>
                  <th className="px-4 py-3">Test Macro F1</th>
                  <th className="px-4 py-3">Artifact</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {models.map((m) => (
                  <tr key={m.id}>
                    <td className="px-4 py-3 font-medium text-navy">{m.version}</td>
                    <td className="px-4 py-3">{m.modelName}</td>
                    <td className="px-4 py-3">
                      {m.metrics?.test?.accuracy != null
                        ? `${(m.metrics.test.accuracy * 100).toFixed(2)}%`
                        : 'N/A'}
                    </td>
                    <td className="px-4 py-3">
                      {m.metrics?.test?.macroF1Score != null
                        ? `${(m.metrics.test.macroF1Score * 100).toFixed(2)}%`
                        : 'N/A'}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`text-xs ${m.fileAvailable ? 'text-success' : 'text-danger'}`}
                      >
                        {m.fileAvailable ? 'Available' : 'Missing'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {m.isActive ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-primary">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Active
                        </span>
                      ) : (
                        <span className="text-xs text-textSecondary">Standby</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right space-x-2">
                      {!m.isActive && m.fileAvailable && (
                        <>
                          <Button size="sm" onClick={() => activateModel(m.id)}>
                            Activate
                          </Button>
                          <Button size="sm" variant="secondary" onClick={() => rollbackModel(m.id)}>
                            <RotateCcw className="w-3.5 h-3.5" /> Rollback
                          </Button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

export function AdminDatasetsPage() {
  const [datasets, setDatasets] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/admin/datasets')
      .then((res) => setDatasets(res.data?.data || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dataset Metadata"
        subtitle="Documented training corpus provenance, splits, and known limitations"
      />
      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : datasets.length === 0 ? (
        <EmptyState
          title="No dataset metadata synced"
          description="Place Fake.csv and True.csv in backend/datasets/ and run python -m ml.train_model to record dataset checksums and split statistics."
        />
      ) : (
        <div className="space-y-4">
          {datasets.map((d) => (
            <Card key={d.id} className="p-6 space-y-3">
              <div className="flex flex-wrap justify-between gap-2">
                <h2 className="font-semibold text-navy text-lg">
                  {d.name} ({d.version})
                </h2>
                <span className="text-xs text-textSecondary">Checksum: {d.checksum?.slice(0, 16)}...</span>
              </div>
              <p className="text-sm text-textSecondary">
                Source: {d.source} • License: {d.license} • Period: {d.publicationPeriod}
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <div className="p-3 rounded-lg bg-canvas">
                  <div className="text-xs text-textSecondary">Total Clean Records</div>
                  <div className="font-semibold text-navy">{d.totalRecords}</div>
                </div>
                <div className="p-3 rounded-lg bg-canvas">
                  <div className="text-xs text-textSecondary">Train Split (70%)</div>
                  <div className="font-semibold text-navy">{d.splitInformation?.trainSize}</div>
                </div>
                <div className="p-3 rounded-lg bg-canvas">
                  <div className="text-xs text-textSecondary">Validation Split (15%)</div>
                  <div className="font-semibold text-navy">{d.splitInformation?.validationSize}</div>
                </div>
                <div className="p-3 rounded-lg bg-canvas">
                  <div className="text-xs text-textSecondary">Test Split (15%)</div>
                  <div className="font-semibold text-navy">{d.splitInformation?.testSize}</div>
                </div>
              </div>
              <p className="text-xs text-textSecondary">{d.limitations}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
