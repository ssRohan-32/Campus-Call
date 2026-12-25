import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, Flag, Search, Trash2 } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import {
  Badge,
  ConfirmDialog,
  DataTable,
  LoadingSpinner,
  PageHeader,
  Pagination,
  TaskStatusBadge,
} from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

export default function ModeratorTaskManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [removeTarget, setRemoveTarget] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/moderation/tasks', {
        search,
        status,
        flagged: flaggedOnly ? 'true' : '',
        page,
        page_size: 12,
      })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, status, flaggedOnly, page]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleFlag = async (task) => {
    try {
      await api.post(`/moderation/tasks/${task.id}/flag`, {
        is_flagged: !task.is_flagged,
        reason: task.is_flagged ? 'Flag cleared after review.' : 'Flagged for suspicious activity.',
      });
      toast.success(task.is_flagged ? 'Flag removed.' : 'Task flagged.');
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const confirmRemove = async () => {
    if (!removeTarget) return;
    try {
      await api.post(`/moderation/tasks/${removeTarget.id}/remove`, {
        reason: 'Removed by moderator for policy compliance.',
      });
      toast.info('Task removed.');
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
          <div className="flex items-center gap-1.5">
            <Link to={`/moderator/tasks/${t.id}`} className="truncate font-bold text-navy-900 hover:text-skyaccent-700">
              {t.title}
            </Link>
            {t.is_flagged && <Badge tone="rose">Flagged</Badge>}
          </div>
          <p className="text-xs text-slate-500">{t.category?.name} · {t.creator?.full_name}</p>
        </div>
      ),
    },
    { key: 'status', header: 'Status', render: (t) => <TaskStatusBadge status={t.status} /> },
    { key: 'pts', header: 'Points', render: (t) => <span className="font-bold text-campusgreen-700">{formatPoints(t.reward_points)}</span> },
    { key: 'deadline', header: 'Deadline', render: (t) => <span className="text-xs text-slate-500">{formatDate(t.deadline)}</span> },
    {
      key: 'actions',
      header: 'Actions',
      render: (t) => (
        <div className="flex items-center gap-1.5">
          <Link to={`/moderator/tasks/${t.id}`} className="btn-secondary px-2.5 py-1.5 text-xs">
            <Eye className="h-3.5 w-3.5" />
          </Link>
          <button
            onClick={() => toggleFlag(t)}
            className="btn-secondary px-2.5 py-1.5 text-xs text-amber-700"
            title={t.is_flagged ? 'Unflag' : 'Flag suspicious'}
          >
            <Flag className="h-3.5 w-3.5" />
          </button>
          {!['completed', 'cancelled'].includes(t.status) && (
            <button
              onClick={() => setRemoveTarget(t)}
              className="btn-secondary px-2.5 py-1.5 text-xs text-rose-600"
              title="Remove task"
            >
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
        eyebrow="Oversight"
        title="Task Management"
        subtitle="Inspect, flag suspicious postings, or remove inappropriate campus tasks."
      />

      <div className="card mb-5 grid grid-cols-1 gap-3 p-4 md:grid-cols-12">
        <div className="relative md:col-span-6">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search tasks by title, creator, location..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field md:col-span-3"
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
        <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 md:col-span-3">
          <input
            type="checkbox"
            checked={flaggedOnly}
            onChange={(e) => {
              setFlaggedOnly(e.target.checked);
              setPage(1);
            }}
          />
          Flagged Only
        </label>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading tasks..." />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No tasks match filters" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      <ConfirmDialog
        open={Boolean(removeTarget)}
        onClose={() => setRemoveTarget(null)}
        onConfirm={confirmRemove}
        tone="danger"
        title="Remove Task?"
        confirmLabel="Remove Task"
        message={`This will cancel "${removeTarget?.title}" and notify the creator (and any assigned student).`}
      />
    </div>
  );
}
