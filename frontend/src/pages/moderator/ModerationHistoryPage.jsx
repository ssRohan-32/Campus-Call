import { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { api } from '../../api/client';
import { Badge, DataTable, LoadingSpinner, PageHeader, Pagination } from '../../components/ui';
import { formatDateTime, labelize } from '../../utils/format';

export default function ModerationHistoryPage() {
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [search, setSearch] = useState('');
  const [actionType, setActionType] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get('/moderation/history', { search, action_type: actionType, page, page_size: 15 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, actionType, page]);

  const toneForAction = (a) => {
    if (a.includes('approve') || a.includes('verify') || a.includes('reactivate')) return 'green';
    if (a.includes('reject') || a.includes('remove') || a.includes('suspend')) return 'rose';
    if (a.includes('flag')) return 'amber';
    return 'sky';
  };

  const columns = [
    { key: 'action', header: 'Action', render: (r) => <Badge tone={toneForAction(r.action_type)}>{labelize(r.action_type)}</Badge> },
    {
      key: 'target',
      header: 'Target',
      render: (r) => (
        <div>
          <p className="font-semibold text-navy-900">{r.task_title || `${labelize(r.target_type)} #${r.target_id}`}</p>
          <p className="text-xs text-slate-400">{r.target_type}</p>
        </div>
      ),
    },
    { key: 'reason', header: 'Explanation / Notes', render: (r) => <p className="max-w-md text-xs text-slate-700">{r.reason}</p> },
    {
      key: 'mod',
      header: 'Moderator',
      render: (r) => (
        <div>
          <p className="text-sm font-semibold text-slate-800">{r.moderator_name}</p>
          <p className="text-[11px] uppercase text-slate-400">{r.moderator_role}</p>
        </div>
      ),
    },
    { key: 'created_at', header: 'Timestamp', render: (r) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(r.created_at)}</span> },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Audit Trail"
        title="Moderation History"
        subtitle="Chronological record of every approval, rejection, completion verification, flag, and report resolution."
      />

      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search moderator, task, or explanation..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field sm:w-56"
          value={actionType}
          onChange={(e) => {
            setActionType(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All Actions</option>
          <option value="approve_task">Approve Task</option>
          <option value="reject_task">Reject Task</option>
          <option value="verify_completion">Verify Completion</option>
          <option value="reject_completion">Reject Completion</option>
          <option value="flag_task">Flag Task</option>
          <option value="remove_task">Remove Task</option>
          <option value="resolve_report">Resolve Report</option>
          <option value="dismiss_report">Dismiss Report</option>
          <option value="suspend_user">Suspend User</option>
          <option value="reactivate_user">Reactivate User</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading moderation log..." />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No moderation history yet" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
