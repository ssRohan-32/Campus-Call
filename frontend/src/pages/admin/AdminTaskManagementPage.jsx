import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, Search, Star, Trash2 } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import {
  ConfirmDialog,
  DataTable,
  LoadingSpinner,
  PageHeader,
  Pagination,
  TaskStatusBadge,
} from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

export default function AdminTaskManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [removeTarget, setRemoveTarget] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/admin/tasks', { search, status, page, page_size: 15 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, status, page]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleFeatured = async (t) => {
    try {
      await api.put(`/admin/tasks/${t.id}/featured`, { is_featured: !t.is_featured });
      toast.success(t.is_featured ? 'Removed from featured.' : 'Marked as featured on homepage!');
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const confirmRemove = async () => {
    if (!removeTarget) return;
    try {
      await api.post(`/moderation/tasks/${removeTarget.id}/remove`, {
        reason: 'Removed by SuperAdmin.',
      });
      toast.info('Task cancelled/removed.');
      setRemoveTarget(null);
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const columns = [
    {
      key: 'title',
      header: 'Task',
      render: (t) => (
        <div className="max-w-xs">
          <Link to={`/admin/tasks/${t.id}`} className="truncate block font-bold text-navy-900 hover:text-skyaccent-700">
            {t.title}
          </Link>
          <p className="text-xs text-slate-500">{t.category?.name} · {t.creator?.full_name}</p>
        </div>
      ),
    },
    { key: 'status', header: 'Status', render: (t) => <TaskStatusBadge status={t.status} /> },
    { key: 'pts', header: 'Points', render: (t) => <span className="font-bold text-campusgreen-700">{formatPoints(t.reward_points)}</span> },
    {
      key: 'featured',
      header: 'Featured',
      render: (t) => (
        <button
          onClick={() => toggleFeatured(t)}
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold transition ${
            t.is_featured ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
          }`}
        >
          <Star className={`h-3.5 w-3.5 ${t.is_featured ? 'fill-amber-500 text-amber-500' : ''}`} />
          {t.is_featured ? 'Featured' : 'Feature'}
        </button>
      ),
    },
    { key: 'deadline', header: 'Deadline', render: (t) => <span className="text-xs text-slate-500">{formatDate(t.deadline)}</span> },
    {
      key: 'actions',
      header: 'Actions',
      render: (t) => (
        <div className="flex items-center gap-1.5">
          <Link to={`/admin/tasks/${t.id}`} className="btn-secondary px-2.5 py-1.5 text-xs">
            <Eye className="h-3.5 w-3.5" />
          </Link>
          {!['completed', 'cancelled'].includes(t.status) && (
            <button onClick={() => setRemoveTarget(t)} className="btn-secondary px-2.5 py-1.5 text-xs text-rose-600">
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Operations"
        title="All Platform Tasks"
        subtitle="Filter, feature tasks on the homepage, inspect submissions, or remove postings."
      />

      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search tasks..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field sm:w-52"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All Statuses</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="pending_verification">Pending Verification</option>
          <option value="completed">Completed</option>
          <option value="rejected">Rejected</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading platform tasks..." />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No tasks found" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      <ConfirmDialog
        open={Boolean(removeTarget)}
        onClose={() => setRemoveTarget(null)}
        onConfirm={confirmRemove}
        tone="danger"
        title="Remove Task?"
        confirmLabel="Remove"
        message={`Cancel and remove "${removeTarget?.title}" from CampusCall?`}
      />
    </div>
  );
}
