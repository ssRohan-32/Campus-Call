import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, XCircle, FileText, ShieldCheck, Calendar, MapPin } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, EmptyState, LoadingSpinner, Modal, PageHeader, Pagination } from '../../components/ui';
import { LOCATION_LABELS } from '../../utils/constants';
import { formatDateTime, formatPoints } from '../../utils/format';

export default function PendingApprovalsPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectReason, setRejectReason] = useState('');

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/moderation/tasks/pending', { page, page_size: 10 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  const handleApprove = async (task) => {
    setBusyId(task.id);
    try {
      await api.post(`/moderation/tasks/${task.id}/approve`, { notes: 'Approved for publication.' });
      toast.success(`Approved "${task.title}". It is now Open to students.`);
      load();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleReject = async (e) => {
    e.preventDefault();
    if (!rejectTarget) return;
    setBusyId(rejectTarget.id);
    try {
      await api.post(`/moderation/tasks/${rejectTarget.id}/reject`, { reason: rejectReason });
      toast.info(`Rejected "${rejectTarget.title}" with explanation.`);
      setRejectTarget(null);
      setRejectReason('');
      load();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Moderation Queue"
        title="Pending Task Approvals"
        subtitle="Verify task clarity, point bounds, safety, and academic integrity before publishing."
      />

      {loading ? (
        <LoadingSpinner label="Loading pending approvals..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="All caught up!"
          description="There are no tasks currently waiting for moderator approval."
        />
      ) : (
        <div className="space-y-4">
          {items.map((task) => (
            <div key={task.id} className="card p-6">
              <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
                <div className="min-w-0 flex-1">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <Badge tone="navy">{task.category?.name}</Badge>
                    <Badge tone="green">{formatPoints(task.reward_points)} pts</Badge>
                    {task.academic_integrity_declared && (
                      <Badge tone="sky">
                        <ShieldCheck className="h-3 w-3" /> Integrity Declared
                      </Badge>
                    )}
                  </div>
                  <h3 className="text-lg font-bold text-navy-900">{task.title}</h3>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                    {task.description}
                  </p>

                  <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-500">
                    <span>Creator: <strong className="text-slate-700">{task.creator?.full_name}</strong> ({task.creator?.student_id_number})</span>
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" /> {LOCATION_LABELS[task.location_type]} · {task.location_details}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Calendar className="h-3.5 w-3.5" /> Due {formatDateTime(task.deadline)}
                    </span>
                    {task.attachment_url && (
                      <a href={task.attachment_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-skyaccent-700 hover:underline">
                        <FileText className="h-3.5 w-3.5" /> {task.attachment_name || 'Attachment'}
                      </a>
                    )}
                  </div>
                </div>

                <div className="flex shrink-0 flex-row gap-2.5 lg:flex-col">
                  <button
                    onClick={() => handleApprove(task)}
                    disabled={busyId === task.id}
                    className="btn-green"
                  >
                    <CheckCircle2 className="h-4 w-4" /> Approve
                  </button>
                  <button
                    onClick={() => {
                      setRejectTarget(task);
                      setRejectReason('');
                    }}
                    disabled={busyId === task.id}
                    className="btn-danger"
                  >
                    <XCircle className="h-4 w-4" /> Reject
                  </button>
                </div>
              </div>
            </div>
          ))}
          <Pagination pagination={pagination} onPageChange={setPage} />
        </div>
      )}

      <Modal
        open={Boolean(rejectTarget)}
        onClose={() => setRejectTarget(null)}
        title="Reject Task Submission"
        subtitle={rejectTarget?.title}
      >
        <form onSubmit={handleReject} className="space-y-4">
          <div>
            <label className="label-text">Explanation Sent to Student</label>
            <textarea
              required
              minLength={5}
              rows={4}
              className="input-field"
              placeholder="Explain clearly why this task cannot be approved (e.g., academic integrity policy, unclear deliverables)..."
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setRejectTarget(null)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={Boolean(busyId)} className="btn-danger">Confirm Rejection</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
