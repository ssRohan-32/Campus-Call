import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { PlusCircle, Eye, Edit3 } from 'lucide-react';
import { api } from '../../api/client';
import {
  DataTable,
  LoadingSpinner,
  PageHeader,
  Pagination,
  TaskStatusBadge,
} from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

const TABS = [
  { value: '', label: 'All' },
  { value: 'pending_approval', label: 'Pending Approval' },
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'pending_verification', label: 'Pending Verification' },
  { value: 'completed', label: 'Completed' },
  { value: 'rejected', label: 'Rejected' },
];

export default function MyPostedTasksPage() {
  const [status, setStatus] = useState('');
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get('/tasks/my-posted', { status, page, page_size: 10 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [status, page]);

  const columns = [
    {
      key: 'title',
      header: 'Task',
      render: (t) => (
        <div>
          <Link to={`/student/tasks/${t.id}`} className="font-bold text-navy-900 hover:text-skyaccent-700">
            {t.title}
          </Link>
          <p className="text-xs text-slate-500">{t.category?.name}</p>
        </div>
      ),
    },
    {
      key: 'reward_points',
      header: 'Points',
      render: (t) => <span className="font-bold text-campusgreen-700">{formatPoints(t.reward_points)} pts</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (t) => <TaskStatusBadge status={t.status} />,
    },
    {
      key: 'assignee',
      header: 'Assigned To',
      render: (t) => t.assignee ? <span className="font-medium text-slate-800">{t.assignee.full_name}</span> : <span className="text-slate-400">—</span>,
    },
    {
      key: 'deadline',
      header: 'Deadline',
      render: (t) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDate(t.deadline)}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (t) => (
        <div className="flex items-center gap-2">
          <Link to={`/student/tasks/${t.id}`} className="btn-secondary px-2.5 py-1.5 text-xs">
            <Eye className="h-3.5 w-3.5" /> View
          </Link>
          {['pending_approval', 'rejected'].includes(t.status) && (
            <Link to={`/student/tasks/create?edit=${t.id}`} className="btn-accent px-2.5 py-1.5 text-xs">
              <Edit3 className="h-3.5 w-3.5" /> Edit
            </Link>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="My Tasks"
        title="My Posted Tasks"
        subtitle="Track moderator approval status, assigned peers, and completion progress."
        actions={
          <Link to="/student/tasks/create" className="btn-primary">
            <PlusCircle className="h-4 w-4" /> Create Task
          </Link>
        }
      />

      <div className="mb-5 flex flex-wrap gap-2">
        {TABS.map((tab) => (
          <button
            key={tab.value || 'all'}
            onClick={() => {
              setStatus(tab.value);
              setPage(1);
            }}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              status === tab.value
                ? 'bg-navy-900 text-white'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingSpinner label="Loading your posted tasks..." />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={items}
            emptyTitle="No posted tasks here"
            emptyDescription="Create a campus task to get help from fellow BRAC University students."
          />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
