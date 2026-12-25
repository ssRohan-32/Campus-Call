import { useEffect, useState } from 'react';
import { Award, TrendingUp, TrendingDown, Search } from 'lucide-react';
import { api } from '../../api/client';
import {
  Badge,
  DataTable,
  LoadingSpinner,
  PageHeader,
  Pagination,
  StatCard,
} from '../../components/ui';
import { TRANSACTION_LABELS } from '../../utils/constants';
import { formatDateTime, formatPoints } from '../../utils/format';

export default function PointsHistoryPage() {
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [type, setType] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/points/summary').then((d) => setSummary(d.summary)).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .get('/points/history', { type, search, page, page_size: 15 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [type, search, page]);

  const columns = [
    {
      key: 'reference_code',
      header: 'Reference',
      render: (r) => <span className="font-mono text-xs font-semibold text-navy-900">{r.reference_code}</span>,
    },
    {
      key: 'transaction_type',
      header: 'Type',
      render: (r) => {
        const meta = TRANSACTION_LABELS[r.transaction_type] || { label: r.transaction_type, color: '' };
        return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${meta.color}`}>{meta.label}</span>;
      },
    },
    {
      key: 'description',
      header: 'Description',
      render: (r) => <span className="text-sm text-slate-700">{r.description}</span>,
    },
    {
      key: 'points_delta',
      header: 'Points',
      render: (r) => (
        <span className={`whitespace-nowrap font-bold ${r.points_delta > 0 ? 'text-campusgreen-600' : 'text-rose-600'}`}>
          {r.points_delta > 0 ? `+${formatPoints(r.points_delta)}` : formatPoints(r.points_delta)} pts
        </span>
      ),
    },
    {
      key: 'balance_after',
      header: 'Balance After',
      render: (r) => <span className="font-semibold text-navy-900">{formatPoints(r.balance_after)} pts</span>,
    },
    {
      key: 'created_at',
      header: 'Date',
      render: (r) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(r.created_at)}</span>,
    },
  ];

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        eyebrow="Points Ledger"
        title="Points History"
        subtitle="Full verified history of every task credit, bonus, adjustment, and reward redemption."
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard label="Available Balance" value={formatPoints(summary?.points_balance || 0)} icon={Award} tone="green" />
        <StatCard label="Lifetime Earned" value={formatPoints(summary?.lifetime_points_earned || 0)} icon={TrendingUp} tone="sky" />
        <StatCard label="Total Redeemed" value={formatPoints(summary?.total_points_redeemed || 0)} icon={TrendingDown} tone="navy" />
      </div>

      <div className="card flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search description or reference code..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field sm:w-52"
          value={type}
          onChange={(e) => {
            setType(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All Transaction Types</option>
          <option value="task_reward">Task Reward</option>
          <option value="reward_redemption">Reward Redemption</option>
          <option value="bonus">Bonus</option>
          <option value="admin_adjustment">Admin Adjustment</option>
          <option value="refund">Refund</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading transactions..." />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={items}
            emptyTitle="No transactions found"
            emptyDescription="Complete tasks or redeem vouchers to build your points history."
          />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
