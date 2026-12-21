import React, { useEffect, useState } from 'react';
import { Plus, RefreshCw, Trash2 } from 'lucide-react';
import api, { getApiErrorMessage } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import {
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  PageHeader,
} from '../../components/ui/Primitives';

export function AdminSourcesPage() {
  const { addToast } = useToast();
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState('');
  const [feedUrl, setFeedUrl] = useState('');
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [description, setDescription] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get('/admin/sources');
      setSources(res.data?.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const addSource = async (e) => {
    e.preventDefault();
    try {
      await api.post('/admin/sources', { name, feedUrl, websiteUrl, description, isActive: true });
      addToast('Verification source added.', 'success');
      setName('');
      setFeedUrl('');
      setWebsiteUrl('');
      setDescription('');
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to add source.'), 'error');
    }
  };

  const toggleSource = async (src) => {
    try {
      await api.patch(`/admin/sources/${src.id}`, { isActive: !src.isActive });
      addToast('Source status updated.', 'success');
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to update source.'), 'error');
    }
  };

  const testSource = async (src) => {
    try {
      const res = await api.post(`/admin/sources/${src.id}/test`);
      const d = res.data?.data;
      addToast(
        d?.connected
          ? `Connected! Retrieved ${d.sampleArticleCount} feed entries.`
          : 'Connection test failed.',
        d?.connected ? 'success' : 'error'
      );
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Connection test failed.'), 'error');
    }
  };

  const removeSource = async (src) => {
    try {
      await api.delete(`/admin/sources/${src.id}`);
      addToast('Source removed.', 'info');
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Failed to remove source.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Verification Sources"
        subtitle="Manage approved HTTPS RSS news feeds (SSRF-protected)"
      />

      <Card className="p-6">
        <h2 className="font-semibold text-navy mb-4">Add Approved HTTPS RSS Source</h2>
        <form onSubmit={addSource} className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <input
            type="text"
            required
            placeholder="Source Name (e.g. BBC News)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="px-3 py-2 rounded-lg border border-borderSubtle text-sm"
          />
          <input
            type="url"
            required
            placeholder="HTTPS RSS Feed URL"
            value={feedUrl}
            onChange={(e) => setFeedUrl(e.target.value)}
            className="px-3 py-2 rounded-lg border border-borderSubtle text-sm"
          />
          <input
            type="url"
            placeholder="Website URL (Optional HTTPS)"
            value={websiteUrl}
            onChange={(e) => setWebsiteUrl(e.target.value)}
            className="px-3 py-2 rounded-lg border border-borderSubtle text-sm"
          />
          <input
            type="text"
            placeholder="Short Description"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="px-3 py-2 rounded-lg border border-borderSubtle text-sm"
          />
          <div className="md:col-span-2">
            <Button type="submit" size="sm">
              <Plus className="w-4 h-4" /> Add Source
            </Button>
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : sources.length === 0 ? (
        <EmptyState title="No verification sources" description="Add an HTTPS RSS feed above." />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-textSecondary border-b border-borderSubtle">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">RSS URL</th>
                  <th className="px-4 py-3">Active</th>
                  <th className="px-4 py-3">Last Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-borderSubtle">
                {sources.map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-3 font-medium text-navy">{s.name}</td>
                    <td className="px-4 py-3 text-xs text-textSecondary max-w-xs truncate">
                      {s.feedUrl}
                    </td>
                    <td className="px-4 py-3">
                      <span className={s.isActive ? 'text-success font-medium' : 'text-textSecondary'}>
                        {s.isActive ? 'Enabled' : 'Disabled'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-textSecondary">{s.lastStatus || 'untested'}</td>
                    <td className="px-4 py-3 text-right space-x-2">
                      <Button size="sm" variant="secondary" onClick={() => testSource(s)}>
                        <RefreshCw className="w-3.5 h-3.5" /> Test
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => toggleSource(s)}>
                        {s.isActive ? 'Disable' : 'Enable'}
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => removeSource(s)}>
                        <Trash2 className="w-4 h-4 text-danger" />
                      </Button>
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

export function AdminFeedbackPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get('/admin/feedback');
      setItems(res.data?.data || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const updateStatus = async (id, status) => {
    try {
      await api.patch(`/admin/feedback/${id}/status`, { status });
      addToast(`Feedback marked as ${status}.`, 'success');
      load();
    } catch (err) {
      addToast(getApiErrorMessage(err, 'Update failed.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Feedback Review"
        subtitle="Review user-reported predictions and evidence issues before considering future dataset updates"
      />
      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : items.length === 0 ? (
        <EmptyState title="No feedback submissions" />
      ) : (
        <Card className="divide-y divide-borderSubtle">
          {items.map((fb) => (
            <div key={fb.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm text-navy">{fb.category}</span>
                  <span className="px-2 py-0.5 text-xs rounded-full bg-slate-100">{fb.status}</span>
                </div>
                <p className="text-sm text-textSecondary mt-1">{fb.message}</p>
                <p className="text-xs text-slate-400 mt-1">
                  {new Date(fb.createdAt).toLocaleString()}
                </p>
              </div>
              <select
                value={fb.status}
                onChange={(e) => updateStatus(fb.id, e.target.value)}
                className="px-3 py-1.5 rounded-lg border border-borderSubtle text-xs bg-white"
              >
                <option value="Open">Open</option>
                <option value="Under Review">Under Review</option>
                <option value="Resolved">Resolved</option>
                <option value="Rejected">Rejected</option>
              </select>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
