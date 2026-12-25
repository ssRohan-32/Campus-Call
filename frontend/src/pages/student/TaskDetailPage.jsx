import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Award,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FileText,
  Flag,
  MapPin,
  ShieldCheck,
  Upload,
  AlertTriangle,
  XCircle,
  Edit3,
} from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import {
  Avatar,
  Badge,
  ConfirmDialog,
  LoadingSpinner,
  Modal,
  TaskStatusBadge,
} from '../../components/ui';
import { LOCATION_LABELS, REPORT_REASONS } from '../../utils/constants';
import { formatDateTime, formatPoints } from '../../utils/format';

export default function TaskDetailPage() {
  const { id } = useParams();
  const { user, refreshUnread } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [task, setTask] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionLoading, setActionLoading] = useState(false);

  const [confirmAccept, setConfirmAccept] = useState(false);
  const [confirmRelease, setConfirmRelease] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportForm, setReportForm] = useState({ reason_category: 'academic_dishonesty', description: '' });

  const loadTask = useCallback(() => {
    setLoading(true);
    setError('');
    api
      .get(`/tasks/${id}`)
      .then((d) => setTask(d.task))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    loadTask();
  }, [loadTask]);

  if (loading) return <LoadingSpinner label="Loading task details..." />;
  if (error || !task) {
    return (
      <div className="card p-8 text-center">
        <p className="text-base font-bold text-rose-700">{error || 'Task not found.'}</p>
        <button onClick={() => navigate(-1)} className="btn-secondary mt-4">
          <ArrowLeft className="h-4 w-4" /> Go Back
        </button>
      </div>
    );
  }

  const isCreator = user?.id === task.creator?.id;
  const isAssignee = user?.id === task.assignee?.id;
  const isStudent = user?.role === 'student';

  const canAccept = isStudent && !isCreator && task.status === 'open';
  const canSubmit = isStudent && isAssignee && task.status === 'in_progress';
  const canRelease = isStudent && isAssignee && task.status === 'in_progress';
  const canEdit = isCreator && ['pending_approval', 'rejected'].includes(task.status);
  const canCancel = isCreator && ['pending_approval', 'rejected', 'open'].includes(task.status);
  const canReport = isStudent && !isCreator && !task.viewer_has_open_report && task.status !== 'cancelled';

  const handleAccept = async () => {
    setActionLoading(true);
    try {
      const res = await api.post(`/tasks/${task.id}/accept`);
      setTask(res.task);
      setConfirmAccept(false);
      refreshUnread();
      toast.success('Task accepted! Check My Accepted Tasks to track progress.');
    } catch (err) {
      toast.error(err.message);
      setConfirmAccept(false);
      loadTask();
    } finally {
      setActionLoading(false);
    }
  };

  const handleRelease = async () => {
    setActionLoading(true);
    try {
      const res = await api.post(`/tasks/${task.id}/release`);
      setTask(res.task);
      setConfirmRelease(false);
      toast.info('Task released back to the open marketplace.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setActionLoading(false);
    }
  };

  const handleCancel = async () => {
    setActionLoading(true);
    try {
      const res = await api.post(`/tasks/${task.id}/cancel`, { reason: 'Cancelled by creator.' });
      setTask(res.task);
      setConfirmCancel(false);
      toast.info('Task cancelled.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setActionLoading(false);
    }
  };

  const handleReport = async (e) => {
    e.preventDefault();
    setActionLoading(true);
    try {
      await api.post(`/tasks/${task.id}/report`, reportForm);
      setReportOpen(false);
      setReportForm({ reason_category: 'academic_dishonesty', description: '' });
      toast.success('Report sent to CampusCall moderators.');
      loadTask();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <button onClick={() => navigate(-1)} className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy-900">
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      {/* Status Alert Banners */}
      {task.status === 'rejected' && task.rejection_reason && (
        <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
          <div>
            <p className="font-bold">Task Rejected by Moderator</p>
            <p className="mt-0.5">{task.rejection_reason}</p>
            {canEdit && (
              <p className="mt-1.5 text-xs font-semibold">
                You can edit and resubmit this task for another moderation review.
              </p>
            )}
          </div>
        </div>
      )}

      {task.status === 'pending_approval' && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-bold">Awaiting Moderator Approval</p>
            <p className="mt-0.5">This task is not yet visible in the public marketplace until reviewed.</p>
          </div>
        </div>
      )}

      {task.is_flagged && (
        <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <Flag className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
          <div>
            <p className="font-bold">Flagged by Moderation Team</p>
            <p className="mt-0.5">{task.flag_reason || 'Under review for policy compliance.'}</p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Main Column */}
        <div className="space-y-6 lg:col-span-8">
          <div className="card p-6 sm:p-8">
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <TaskStatusBadge status={task.status} />
              <Badge tone="navy">{task.category?.name}</Badge>
              {task.category?.is_academic && (
                <Badge tone="sky">
                  <ShieldCheck className="h-3 w-3" /> Learning Assistance
                </Badge>
              )}
            </div>

            <h1 className="font-display text-2xl font-extrabold tracking-tight text-navy-900 sm:text-3xl">
              {task.title}
            </h1>

            <div className="mt-5 whitespace-pre-line text-sm leading-relaxed text-slate-700 sm:text-base">
              {task.description}
            </div>

            {task.attachment_url && (
              <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">Attached File</p>
                <a
                  href={task.attachment_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 text-sm font-semibold text-skyaccent-700 hover:underline"
                >
                  <FileText className="h-4 w-4" />
                  {task.attachment_name || 'Download attachment'}
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            )}
          </div>

          {/* Submissions History */}
          {task.submissions && task.submissions.length > 0 && (
            <div className="card p-6">
              <h2 className="mb-4 text-lg font-bold text-navy-900">Completion Submissions</h2>
              <div className="space-y-4">
                {task.submissions.map((s) => (
                  <div key={s.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-bold text-navy-900">{s.student_name}</span>
                      <Badge tone={s.status === 'approved' ? 'green' : s.status === 'rejected' ? 'rose' : 'purple'}>
                        {s.status.toUpperCase()}
                      </Badge>
                    </div>
                    <p className="mt-2 whitespace-pre-line text-sm text-slate-700">{s.submission_notes}</p>
                    <div className="mt-3 flex flex-wrap gap-4 text-xs">
                      {s.evidence_url && (
                        <a href={s.evidence_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-skyaccent-700 hover:underline">
                          <FileText className="h-3.5 w-3.5" /> {s.evidence_name || 'View Evidence File'}
                        </a>
                      )}
                      {s.external_link && (
                        <a href={s.external_link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-skyaccent-700 hover:underline">
                          <ExternalLink className="h-3.5 w-3.5" /> External Proof Link
                        </a>
                      )}
                    </div>
                    {s.review_notes && (
                      <div className="mt-3 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
                        <span className="font-bold text-navy-900">Moderator note ({s.reviewer_name || 'Staff'}): </span>
                        {s.review_notes}
                      </div>
                    )}
                    <p className="mt-2 text-[11px] text-slate-400">Submitted {formatDateTime(s.submitted_at)}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Staff Moderation History */}
          {task.moderation_history && task.moderation_history.length > 0 && (
            <div className="card p-6">
              <h2 className="mb-3 text-base font-bold text-navy-900">Moderation Log</h2>
              <div className="divide-y divide-slate-100">
                {task.moderation_history.map((m) => (
                  <div key={m.id} className="py-2.5 text-sm">
                    <div className="flex justify-between gap-2">
                      <span className="font-semibold text-navy-800">{m.action_type.replace(/_/g, ' ')}</span>
                      <span className="text-xs text-slate-400">{formatDateTime(m.created_at)}</span>
                    </div>
                    <p className="text-xs text-slate-600">{m.moderator_name}: {m.reason}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Side Column */}
        <div className="space-y-4 lg:col-span-4">
          <div className="card p-6">
            <div className="mb-4 flex items-center justify-between rounded-xl bg-campusgreen-50 p-4 ring-1 ring-inset ring-campusgreen-200">
              <span className="text-xs font-bold uppercase tracking-wide text-campusgreen-700">Task Reward</span>
              <span className="inline-flex items-center gap-1.5 font-display text-2xl font-extrabold text-campusgreen-700">
                <Award className="h-5 w-5" /> {formatPoints(task.reward_points)} pts
              </span>
            </div>

            <div className="space-y-3 text-sm">
              <div className="flex items-start gap-2.5">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Location</p>
                  <p className="font-medium text-slate-800">
                    {LOCATION_LABELS[task.location_type]} · {task.location_details}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5">
                <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Deadline</p>
                  <p className="font-medium text-slate-800">{formatDateTime(task.deadline)}</p>
                </div>
              </div>
            </div>

            <div className="mt-5 space-y-2.5 border-t border-slate-100 pt-5">
              {canAccept && (
                <button onClick={() => setConfirmAccept(true)} className="btn-green w-full">
                  <CheckCircle2 className="h-4 w-4" /> Accept This Task
                </button>
              )}
              {canSubmit && (
                <Link to={`/student/tasks/${task.id}/submit`} className="btn-primary w-full">
                  <Upload className="h-4 w-4" /> Submit Completion Proof
                </Link>
              )}
              {canRelease && (
                <button onClick={() => setConfirmRelease(true)} className="btn-secondary w-full">
                  Release Task Back
                </button>
              )}
              {canEdit && (
                <Link to={`/student/tasks/create?edit=${task.id}`} className="btn-accent w-full">
                  <Edit3 className="h-4 w-4" /> {task.status === 'rejected' ? 'Edit & Resubmit' : 'Edit Task'}
                </Link>
              )}
              {canCancel && (
                <button onClick={() => setConfirmCancel(true)} className="btn-secondary w-full text-rose-600 hover:bg-rose-50">
                  Cancel Task
                </button>
              )}
              {canReport && (
                <button onClick={() => setReportOpen(true)} className="btn-secondary w-full text-xs text-slate-600">
                  <Flag className="h-3.5 w-3.5" /> Report Task
                </button>
              )}
              {task.viewer_has_open_report && (
                <p className="text-center text-xs font-medium text-amber-700">
                  You have an open report on this task.
                </p>
              )}
            </div>
          </div>

          <div className="card p-5">
            <p className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Posted By</p>
            <div className="flex items-center gap-3">
              <Avatar name={task.creator?.full_name} />
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-navy-900">{task.creator?.full_name}</p>
                <p className="truncate text-xs text-slate-500">{task.creator?.department || 'BRAC University'}</p>
              </div>
            </div>
            {task.assignee && (
              <div className="mt-4 border-t border-slate-100 pt-4">
                <p className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-400">Assigned To</p>
                <div className="flex items-center gap-3">
                  <Avatar name={task.assignee?.full_name} size="sm" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-bold text-navy-900">{task.assignee?.full_name}</p>
                    <p className="truncate text-xs text-slate-500">{task.assignee?.department || 'BRAC University'}</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Dialogs */}
      <ConfirmDialog
        open={confirmAccept}
        onClose={() => setConfirmAccept(false)}
        onConfirm={handleAccept}
        loading={actionLoading}
        tone="green"
        title="Accept This Campus Task?"
        confirmLabel="Yes, Accept Task"
        message={`By accepting "${task.title}", you commit to completing it before ${formatDateTime(task.deadline)} and submitting completion proof for moderator review to earn ${task.reward_points} points.`}
      />

      <ConfirmDialog
        open={confirmRelease}
        onClose={() => setConfirmRelease(false)}
        onConfirm={handleRelease}
        loading={actionLoading}
        title="Release This Task?"
        confirmLabel="Release Task"
        message="This task will return to Open status so another BRAC University student can pick it up."
      />

      <ConfirmDialog
        open={confirmCancel}
        onClose={() => setConfirmCancel(false)}
        onConfirm={handleCancel}
        loading={actionLoading}
        tone="danger"
        title="Cancel This Task?"
        confirmLabel="Cancel Task"
        message="Cancelled tasks cannot be reopened. Are you sure you want to cancel this posting?"
      />

      <Modal open={reportOpen} onClose={() => setReportOpen(false)} title="Report Task" subtitle="Help keep CampusCall safe and academically honest.">
        <form onSubmit={handleReport} className="space-y-4">
          <div>
            <label className="label-text">Reason</label>
            <select
              className="input-field"
              value={reportForm.reason_category}
              onChange={(e) => setReportForm({ ...reportForm, reason_category: e.target.value })}
            >
              {REPORT_REASONS.map((r) => (
                <option key={r.value} value={r.value}>{r.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label-text">Explanation</label>
            <textarea
              required
              minLength={10}
              rows={4}
              className="input-field"
              placeholder="Explain why this task should be reviewed by moderators..."
              value={reportForm.description}
              onChange={(e) => setReportForm({ ...reportForm, description: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setReportOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={actionLoading} className="btn-danger">
              {actionLoading ? 'Submitting...' : 'Submit Report'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
