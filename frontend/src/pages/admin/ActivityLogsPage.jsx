import { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { api } from '../../api/client';
import { Badge, DataTable, LoadingSpinner, PageHeader, Pagination } from '../../components/ui';
import { formatDateTime, labelize } from '../../utils/format';

export default function ActivityLogsPage() {
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [search, setSearch] = useState('');
  const [entityType, setEntityType] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get('/admin/activity-logs', { search, entity_type: entityType, page, page_size: 25 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, entityType, page]);

  const columns = [
    { key: 'action', header: 'Action', render: (r) => <Badge tone="navy">{labelize(r.action)}</Badge> },
    {
      key: 'actor',
      header: 'Actor',
      render: (r) => (
        <div>
          <p className="font-semibold text-navy-900">{r.actor_name}</p>
          <p className="text-[11px] uppercase text-slate-400">{r.actor_role || 'system'}</p>
        </div>
      ),
    },
    { key: 'entity', header: 'Entity', render: (r) => <span className="text-xs font-medium text-slate-500">{r.entity_type}{r.entity_id ? ` #${r.entity_id}` : ''}</span> },
    { key: 'summary', header: 'Summary', render: (r) => <p className="max-w-lg text-xs text-slate-700">{r.summary}</p> },
    { key: 'created_at', header: 'Time', render: (r) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(r.created_at)}</span> },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Audit Stream"
        title="Platform Activity Logs"
        subtitle="Monitor registrations, task transitions, moderation actions, rewards, and configuration changes."
      />

      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search actor, action, or summary..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field sm:w-48"
          value={entityType}
          onChange={(e) => {
            setEntityType(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All Entities</option>
          <option value="user">Users</option>
          <option value="task">Tasks</option>
          <option value="submission">Submissions</option>
          <option value="report">Reports</option>
          <option value="reward">Rewards</option>
          <option value="partner">Partners</option>
          <option value="category">Categories</option>
          <option value="setting">Settings</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No activity logs match" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
