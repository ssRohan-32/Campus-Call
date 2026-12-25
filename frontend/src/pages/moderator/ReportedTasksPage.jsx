import { useCallback, useEffect, useState } from 'react';
import { Flag, CheckCircle2, Trash2 } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, EmptyState, LoadingSpinner, Modal, PageHeader, Pagination, TaskStatusBadge } from '../../components/ui';
import { formatDateTime, labelize } from '../../utils/format';

export default function ReportedTasksPage() {
  const toast = useToast();
  const [statusFilter, setStatusFilter] = useState('open');
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [target, setTarget] = useState(null);
  const [form, setForm] = useState({ status: 'resolved', resolution_notes: '', remove_task: false, flag_task: false });
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/moderation/reports', { status: statusFilter, page, page_size: 10 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [statusFilter, page]);

  useEffect(() => {
    load();
  }, [load]);

  const handleResolve = async (e) => {
    e.preventDefault();
    if (!target) return;
    setSaving(true);
    try {
      await api.post(`/moderation/reports/${target.id}/resolve`, form);
      toast.success('Report updated.');
      setTarget(null);
      load();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Content Safety"
        title="Reported Tasks"
        subtitle="Investigate flagged postings, dismiss false alarms, or remove policy-violating tasks."
      />

      <div className="mb-5 flex flex-wrap gap-2">
        {[
          { value: 'open', label: 'Open' },
          { value: 'investigating', label: 'Investigating' },
          { value: 'resolved', label: 'Resolved' },
          { value: 'dismissed', label: 'Dismissed' },
          { value: '', label: 'All' },
        ].map((t) => (
          <button
            key={t.value || 'all'}
            onClick={() => {
              setStatusFilter(t.value);
              setPage(1);
            }}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              statusFilter === t.value
                ? 'bg-navy-900 text-white'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingSpinner label="Loading reports..." />
      ) : items.length === 0 ? (
        <EmptyState icon={CheckCircle2} title="No reports found" description="No task reports match this filter." />
      ) : (
        <div className="space-y-4">
          {items.map((rep) => (
            <div key={rep.id} className="card p-6">
              <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
                <div className="min-w-0 flex-1">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <Badge tone={rep.status === 'open' ? 'rose' : rep.status === 'resolved' ? 'green' : 'amber'}>
                      {labelize(rep.status)}
                    </Badge>
                    <Badge tone="navy">{labelize(rep.reason_category)}</Badge>
                    <TaskStatusBadge status={rep.task_status} />
                  </div>
                  <h3 className="text-lg font-bold text-navy-900">{rep.task_title}</h3>
                  <p className="text-xs text-slate-500">
                    Reported by <strong>{rep.reporter_name}</strong> · Task creator: {rep.creator_name} · {formatDateTime(rep.created_at)}
                  </p>
                  <p className="mt-3 rounded-xl bg-slate-50 p-3.5 text-sm text-slate-700">{rep.description}</p>
                  {rep.resolution_notes && (
                    <p className="mt-2 text-xs text-slate-500">
                      <strong>Resolution ({rep.handler_name}):</strong> {rep.resolution_notes}
                    </p>
                  )}
                </div>

                {['open', 'investigating'].includes(rep.status) && (
                  <button
                    onClick={() => {
                      setTarget(rep);
                      setForm({ status: 'resolved', resolution_notes: '', remove_task: false, flag_task: false });
                    }}
                    className="btn-primary shrink-0"
                  >
                    <Flag className="h-4 w-4" /> Review Report
                  </button>
                )}
              </div>
            </div>
          ))}
          <Pagination pagination={pagination} onPageChange={setPage} />
        </div>
      )}

      <Modal
        open={Boolean(target)}
        onClose={() => setTarget(null)}
        title="Resolve Task Report"
        subtitle={target?.task_title}
      >
        <form onSubmit={handleResolve} className="space-y-4">
          <div>
            <label className="label-text">Outcome</label>
            <select
              className="input-field"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
            >
              <option value="investigating">Mark Investigating</option>
              <option value="resolved">Resolve Report</option>
              <option value="dismissed">Dismiss Report</option>
            </select>
          </div>
          <div>
            <label className="label-text">Resolution Notes</label>
            <textarea
              required
              minLength={5}
              rows={4}
              className="input-field"
              placeholder="Document your moderation finding..."
              value={form.resolution_notes}
              onChange={(e) => setForm({ ...form, resolution_notes: e.target.value })}
            />
          </div>
          <div className="space-y-2 rounded-xl bg-slate-50 p-3.5 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.flag_task}
                onChange={(e) => setForm({ ...form, flag_task: e.target.checked })}
              />
              <span>Flag task as suspicious for visibility</span>
            </label>
            <label className="flex items-center gap-2 text-rose-700">
              <input
                type="checkbox"
                checked={form.remove_task}
                onChange={(e) => setForm({ ...form, remove_task: e.target.checked })}
              />
              <span className="inline-flex items-center gap-1 font-semibold">
                <Trash2 className="h-3.5 w-3.5" /> Remove / cancel the reported task
              </span>
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setTarget(null)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Saving...' : 'Save Decision'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
