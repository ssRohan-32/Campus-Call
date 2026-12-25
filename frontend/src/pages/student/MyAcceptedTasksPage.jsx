import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Upload, Eye } from 'lucide-react';
import { api } from '../../api/client';
import {
  DataTable,
  LoadingSpinner,
  PageHeader,
  Pagination,
  TaskStatusBadge,
} from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

export default function MyAcceptedTasksPage() {
  const [status, setStatus] = useState('');
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get('/tasks/my-accepted', { status, page, page_size: 10 })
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
          <p className="text-xs text-slate-500">Posted by {t.creator?.full_name}</p>
        </div>
      ),
    },
    {
      key: 'reward_points',
      header: 'Reward',
      render: (t) => <span className="font-bold text-campusgreen-700">+{formatPoints(t.reward_points)} pts</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (t) => <TaskStatusBadge status={t.status} />,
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
            <Eye className="h-3.5 w-3.5" /> Details
          </Link>
          {t.status === 'in_progress' && (
            <Link to={`/student/tasks/${t.id}/submit`} className="btn-primary px-2.5 py-1.5 text-xs">
              <Upload className="h-3.5 w-3.5" /> Submit Proof
            </Link>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="My Work"
        title="My Accepted Tasks"
        subtitle="Complete your assigned tasks and submit proof to earn verified reward points."
        actions={
          <Link to="/student/tasks" className="btn-primary">
            <Search className="h-4 w-4" /> Find More Tasks
          </Link>
        }
      />

      <div className="mb-5 flex flex-wrap gap-2">
        {[
          { value: '', label: 'All' },
          { value: 'in_progress', label: 'In Progress' },
          { value: 'pending_verification', label: 'Pending Verification' },
          { value: 'completed', label: 'Completed' },
        ].map((tab) => (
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
        <LoadingSpinner label="Loading accepted tasks..." />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={items}
            emptyTitle="No accepted tasks yet"
            emptyDescription="Browse approved open tasks in the marketplace to earn reward points."
          />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
