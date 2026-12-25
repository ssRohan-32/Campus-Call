import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ShieldCheck, Send, ArrowLeft } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { FileDropzone, LoadingSpinner, PageHeader } from '../../components/ui';

function defaultDeadline() {
  const d = new Date(Date.now() + 5 * 24 * 60 * 60 * 1000);
  return d.toISOString().slice(0, 16);
}

export default function CreateTaskPage() {
  const [searchParams] = useSearchParams();
  const editId = searchParams.get('edit');
  const navigate = useNavigate();
  const toast = useToast();

  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [attachment, setAttachment] = useState(null);

  const [form, setForm] = useState({
    title: '',
    description: '',
    category_id: '',
    reward_points: 80,
    deadline: defaultDeadline(),
    location_type: 'campus',
    location_details: '',
    academic_integrity_declared: false,
  });

  useEffect(() => {
    const load = async () => {
      try {
        const catRes = await api.get('/public/categories');
        const list = catRes.items || [];
        setCategories(list);
        if (editId) {
          const taskRes = await api.get(`/tasks/${editId}`);
          const t = taskRes.task;
          setForm({
            title: t.title,
            description: t.description,
            category_id: String(t.category?.id || ''),
            reward_points: t.reward_points,
            deadline: t.deadline ? t.deadline.slice(0, 16) : defaultDeadline(),
            location_type: t.location_type,
            location_details: t.location_details,
            academic_integrity_declared: Boolean(t.academic_integrity_declared),
          });
        } else if (list.length > 0) {
          setForm((prev) => ({
            ...prev,
            category_id: String(list[0].id),
            reward_points: Math.max(list[0].min_points, 80),
          }));
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [editId]);

  const selectedCat = categories.find((c) => String(c.id) === String(form.category_id));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (selectedCat?.is_academic && !form.academic_integrity_declared) {
      setError('Please confirm the Academic Integrity declaration for academic learning tasks.');
      return;
    }

    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('title', form.title);
      fd.append('description', form.description);
      fd.append('category_id', form.category_id);
      fd.append('reward_points', String(form.reward_points));
      fd.append('deadline', new Date(form.deadline).toISOString());
      fd.append('location_type', form.location_type);
      fd.append('location_details', form.location_details);
      fd.append('academic_integrity_declared', String(form.academic_integrity_declared));
      if (editId) fd.append('resubmit', 'true');
      if (attachment) fd.append('attachment', attachment);

      const res = editId
        ? await api.upload(`/tasks/${editId}`, fd, 'PUT')
        : await api.upload('/tasks', fd, 'POST');

      toast.success(res.message || 'Task submitted for moderator review!');
      navigate(`/student/tasks/${res.task.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading task form..." />;

  return (
    <div className="mx-auto max-w-3xl animate-fade-in">
      <button onClick={() => navigate(-1)} className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy-900">
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      <PageHeader
        eyebrow={editId ? 'Update & Resubmit' : 'New Campus Task'}
        title={editId ? 'Edit Task Submission' : 'Create a Campus Task'}
        subtitle="New tasks receive Pending Approval status and go live once verified by a moderator."
      />

      <div className="card p-6 sm:p-8">
        {error && (
          <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="label-text">Task Title</label>
            <input
              required
              minLength={5}
              maxLength={160}
              className="input-field"
              placeholder="e.g., CSE220 Graph Algorithms Whiteboard Review"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">Category</label>
              <select
                required
                className="input-field"
                value={form.category_id}
                onChange={(e) => {
                  const next = categories.find((c) => String(c.id) === e.target.value);
                  setForm((prev) => ({
                    ...prev,
                    category_id: e.target.value,
                    reward_points: next
                      ? Math.min(next.max_points, Math.max(next.min_points, Number(prev.reward_points) || next.min_points))
                      : prev.reward_points,
                  }));
                }}
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.min_points}–{c.max_points} pts)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="label-text">
                Reward Points {selectedCat ? `(${selectedCat.min_points}–${selectedCat.max_points})` : ''}
              </label>
              <input
                type="number"
                required
                min={selectedCat?.min_points || 10}
                max={selectedCat?.max_points || 500}
                className="input-field"
                value={form.reward_points}
                onChange={(e) => setForm({ ...form, reward_points: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label className="label-text">Task Description</label>
            <textarea
              required
              minLength={20}
              maxLength={4000}
              rows={5}
              className="input-field"
              placeholder="Describe clearly what assistance is needed, expectations, and deliverables..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="label-text">Location Type</label>
              <select
                className="input-field"
                value={form.location_type}
                onChange={(e) => setForm({ ...form, location_type: e.target.value })}
              >
                <option value="campus">On Campus</option>
                <option value="online">Online</option>
                <option value="hybrid">Hybrid</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="label-text">Campus Room / Online Platform</label>
              <input
                required
                minLength={2}
                maxLength={200}
                className="input-field"
                placeholder="e.g., Ayesha Abed Library Zone 3 or Google Meet"
                value={form.location_details}
                onChange={(e) => setForm({ ...form, location_details: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label className="label-text">Deadline</label>
            <input
              type="datetime-local"
              required
              className="input-field"
              value={form.deadline}
              onChange={(e) => setForm({ ...form, deadline: e.target.value })}
            />
          </div>

          <FileDropzone
            file={attachment}
            onFileChange={setAttachment}
            label="Optional Attachment (Reference Notes, Diagram, Flyer)"
          />

          <div
            className={`rounded-xl border p-4 ${
              selectedCat?.is_academic
                ? 'border-skyaccent-200 bg-skyaccent-50/70'
                : 'border-slate-200 bg-slate-50/70'
            }`}
          >
            <label className="flex cursor-pointer items-start gap-3 text-sm text-slate-700">
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 rounded border-slate-300 text-navy-800 focus:ring-skyaccent-500"
                checked={form.academic_integrity_declared}
                onChange={(e) => setForm({ ...form, academic_integrity_declared: e.target.checked })}
              />
              <span>
                <span className="inline-flex items-center gap-1 font-bold text-navy-900">
                  <ShieldCheck className="h-4 w-4 text-skyaccent-600" />
                  Academic Integrity Pledge {selectedCat?.is_academic && <span className="text-rose-600">*</span>}
                </span>
                <span className="mt-0.5 block text-xs leading-relaxed text-slate-600">
                  I confirm this task does not request anyone to complete graded assignments, quizzes, exams, or lab reports on my behalf. Academic requests are strictly for learning support and concept review.
                </span>
              </span>
            </label>
          </div>

          <div className="flex flex-wrap justify-end gap-3 pt-2">
            <button type="button" onClick={() => navigate(-1)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="btn-primary">
              <Send className="h-4 w-4" />
              {submitting ? 'Submitting...' : editId ? 'Save & Resubmit for Approval' : 'Submit for Approval'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
