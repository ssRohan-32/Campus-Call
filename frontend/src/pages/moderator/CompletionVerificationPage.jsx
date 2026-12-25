import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, ExternalLink, FileText, XCircle, Award } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, EmptyState, LoadingSpinner, Modal, PageHeader, Pagination } from '../../components/ui';
import { formatDateTime, formatPoints } from '../../utils/format';

export default function CompletionVerificationPage() {
  const toast = useToast();
  const [statusFilter, setStatusFilter] = useState('pending');
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  const [rejectTarget, setRejectTarget] = useState(null);
  const [reviewNotes, setReviewNotes] = useState('');

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/moderation/submissions', { status: statusFilter, page, page_size: 10 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [statusFilter, page]);

  useEffect(() => {
    load();
  }, [load]);

  const handleVerify = async (sub) => {
    setBusyId(sub.id);
    try {
      const res = await api.post(`/moderation/submissions/${sub.id}/verify`, {
        review_notes: 'Completion evidence verified.',
      });
      toast.success(`Verified! +${res.points_awarded} pts credited to ${sub.student?.full_name}.`);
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
      await api.post(`/moderation/submissions/${rejectTarget.id}/reject`, {
        review_notes: reviewNotes,
      });
      toast.info('Submission returned to student for revision.');
      setRejectTarget(null);
      setReviewNotes('');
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
        eyebrow="Verification Queue"
        title="Task Completion Verification"
        subtitle="Approving a completion submission atomically credits reward points to the student exactly once."
      />

      <div className="mb-5 flex gap-2">
        {[
          { value: 'pending', label: 'Pending' },
          { value: 'approved', label: 'Approved' },
          { value: 'rejected', label: 'Returned / Rejected' },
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
        <LoadingSpinner label="Loading completion submissions..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No submissions in this queue"
          description="Submitted completion proofs will appear here for moderator verification."
        />
      ) : (
        <div className="space-y-4">
          {items.map((sub) => (
            <div key={sub.id} className="card p-6">
              <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
                <div className="min-w-0 flex-1">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <Badge tone={sub.status === 'approved' ? 'green' : sub.status === 'rejected' ? 'rose' : 'purple'}>
                      {sub.status.toUpperCase()}
                    </Badge>
                    <Badge tone="navy">{sub.category_name}</Badge>
                    <span className="inline-flex items-center gap-1 rounded-full bg-campusgreen-50 px-2.5 py-0.5 text-xs font-bold text-campusgreen-700 ring-1 ring-inset ring-campusgreen-200">
                      <Award className="h-3.5 w-3.5" /> {formatPoints(sub.task_reward_points)} pts
                    </span>
                  </div>

                  <h3 className="text-lg font-bold text-navy-900">{sub.task_title}</h3>
                  <p className="text-xs text-slate-500">
                    Completed by <strong className="text-slate-700">{sub.student?.full_name}</strong> ({sub.student?.student_id_number}) · Task creator: {sub.creator_name} · Submitted {formatDateTime(sub.submitted_at)}
                  </p>

                  <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700 whitespace-pre-line">
                    {sub.submission_notes}
                  </div>

                  <div className="mt-3 flex flex-wrap gap-4 text-xs">
                    {sub.evidence_url && (
                      <a href={sub.evidence_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 font-semibold text-skyaccent-700 hover:underline">
                        <FileText className="h-4 w-4" /> {sub.evidence_name || 'Download Evidence File'}
                      </a>
                    )}
                    {sub.external_link && (
                      <a href={sub.external_link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 font-semibold text-skyaccent-700 hover:underline">
                        <ExternalLink className="h-4 w-4" /> Open External Link
                      </a>
                    )}
                  </div>

                  {sub.review_notes && (
                    <p className="mt-2.5 text-xs text-slate-500">
                      <strong>Review notes ({sub.reviewer_name || 'Staff'}):</strong> {sub.review_notes}
                    </p>
                  )}
                </div>

                {sub.status === 'pending' && (
                  <div className="flex shrink-0 flex-row gap-2.5 lg:flex-col">
                    <button
                      onClick={() => handleVerify(sub)}
                      disabled={busyId === sub.id}
                      className="btn-green"
                    >
                      <CheckCircle2 className="h-4 w-4" /> Verify &amp; Credit
                    </button>
                    <button
                      onClick={() => {
                        setRejectTarget(sub);
                        setReviewNotes('');
                      }}
                      disabled={busyId === sub.id}
                      className="btn-danger"
                    >
                      <XCircle className="h-4 w-4" /> Reject Proof
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
          <Pagination pagination={pagination} onPageChange={setPage} />
        </div>
      )}

      <Modal
        open={Boolean(rejectTarget)}
        onClose={() => setRejectTarget(null)}
        title="Reject Completion Submission"
        subtitle={rejectTarget?.task_title}
      >
        <form onSubmit={handleReject} className="space-y-4">
          <div>
            <label className="label-text">Feedback for Revision</label>
            <textarea
              required
              minLength={5}
              rows={4}
              className="input-field"
              placeholder="Tell the student what additional evidence or work is needed..."
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setRejectTarget(null)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={Boolean(busyId)} className="btn-danger">Return Submission</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
