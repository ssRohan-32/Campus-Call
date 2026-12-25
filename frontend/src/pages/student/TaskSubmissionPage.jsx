import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Award, Send } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { FileDropzone, LoadingSpinner, PageHeader, TaskStatusBadge } from '../../components/ui';
import { formatPoints } from '../../utils/format';

export default function TaskSubmissionPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [task, setTask] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [notes, setNotes] = useState('');
  const [externalLink, setExternalLink] = useState('');
  const [evidence, setEvidence] = useState(null);

  useEffect(() => {
    api
      .get(`/tasks/${id}`)
      .then((d) => setTask(d.task))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('submission_notes', notes);
      if (externalLink.trim()) fd.append('external_link', externalLink.trim());
      if (evidence) fd.append('evidence', evidence);

      await api.upload(`/tasks/${id}/submit`, fd, 'POST');
      toast.success('Completion proof submitted! A moderator will verify it shortly.');
      navigate(`/student/tasks/${id}`, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading task..." />;
  if (!task) {
    return (
      <div className="card p-8 text-center">
        <p className="font-bold text-rose-700">{error || 'Task not found.'}</p>
        <button onClick={() => navigate(-1)} className="btn-secondary mt-4">Back</button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl animate-fade-in">
      <button onClick={() => navigate(-1)} className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy-900">
        <ArrowLeft className="h-4 w-4" /> Back to Task
      </button>

      <PageHeader
        eyebrow="Completion Proof"
        title="Submit Task Completion"
        subtitle="Provide clear evidence so CampusCall moderators can verify your work and credit points."
      />

      <div className="card mb-5 flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <TaskStatusBadge status={task.status} />
          <h2 className="mt-2 text-lg font-bold text-navy-900">{task.title}</h2>
          <p className="text-xs text-slate-500">Posted by {task.creator?.full_name}</p>
        </div>
        <div className="rounded-xl bg-campusgreen-50 px-4 py-2.5 text-right ring-1 ring-inset ring-campusgreen-200">
          <p className="text-[11px] font-bold uppercase tracking-wide text-campusgreen-700">Reward Upon Verification</p>
          <p className="inline-flex items-center gap-1 font-display text-xl font-extrabold text-campusgreen-700">
            <Award className="h-5 w-5" /> +{formatPoints(task.reward_points)} pts
          </p>
        </div>
      </div>

      {task.status !== 'in_progress' ? (
        <div className="card p-6 text-center text-sm text-slate-600">
          Completion proof can only be submitted while a task is <strong>In Progress</strong>.
          Current status: <strong>{task.status.replace(/_/g, ' ')}</strong>.
        </div>
      ) : (
        <div className="card p-6 sm:p-8">
          {error && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="label-text">Completion Summary Notes</label>
              <textarea
                required
                minLength={10}
                rows={5}
                className="input-field"
                placeholder="Summarize what you completed, when/where you met, and any helpful deliverables..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <div>
              <label className="label-text">External Evidence Link (Optional)</label>
              <input
                type="url"
                className="input-field"
                placeholder="https://drive.google.com/... or Figma / GitHub link"
                value={externalLink}
                onChange={(e) => setExternalLink(e.target.value)}
              />
            </div>

            <FileDropzone
              file={evidence}
              onFileChange={setEvidence}
              label="Upload Proof File (Optional Screenshot, Photo, PDF, or ZIP)"
            />

            <div className="flex justify-end gap-3 pt-2">
              <button type="button" onClick={() => navigate(-1)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={submitting} className="btn-green">
                <Send className="h-4 w-4" />
                {submitting ? 'Submitting...' : 'Submit for Verification'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
