import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Coins, Plus, Search, Settings } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { DataTable, LoadingSpinner, Modal, PageHeader, Pagination } from '../../components/ui';
import { TRANSACTION_LABELS } from '../../utils/constants';
import { formatDateTime, formatPoints } from '../../utils/format';

export default function PointsManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [students, setStudents] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [search, setSearch] = useState('');
  const [type, setType] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    student_id: '',
    points_delta: 50,
    transaction_type: 'bonus',
    reason: '',
  });

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/admin/points/transactions', { search, type, page, page_size: 20 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, type, page]);

  useEffect(() => {
    load();
    api.get('/admin/students', { page: 1, page_size: 100 }).then((d) => setStudents(d.items || [])).catch(() => {});
  }, [load]);

  const handleAdjust = async (e) => {
    e.preventDefault();
    try {
      await api.post('/admin/points/adjust', {
        ...form,
        student_id: Number(form.student_id),
        points_delta: Number(form.points_delta),
      });
      toast.success('Points transaction recorded.');
      setOpen(false);
      setForm({ student_id: '', points_delta: 50, transaction_type: 'bonus', reason: '' });
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const columns = [
    { key: 'ref', header: 'Reference', render: (r) => <span className="font-mono text-xs font-bold text-navy-900">{r.reference_code}</span> },
    {
      key: 'student',
      header: 'Student',
      render: (r) => (
        <div>
          <p className="font-semibold text-navy-900">{r.student_name}</p>
          <p className="text-xs text-slate-400">{r.student_id_number}</p>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      render: (r) => {
        const m = TRANSACTION_LABELS[r.transaction_type] || { label: r.transaction_type, color: '' };
        return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${m.color}`}>{m.label}</span>;
      },
    },
    { key: 'desc', header: 'Description', render: (r) => <span className="text-xs text-slate-700">{r.description}</span> },
    {
      key: 'delta',
      header: 'Delta',
      render: (r) => (
        <span className={`font-bold ${r.points_delta > 0 ? 'text-campusgreen-600' : 'text-rose-600'}`}>
          {r.points_delta > 0 ? `+${formatPoints(r.points_delta)}` : formatPoints(r.points_delta)}
        </span>
      ),
    },
    { key: 'bal', header: 'Balance After', render: (r) => <span className="font-semibold">{formatPoints(r.balance_after)}</span> },
    { key: 'date', header: 'Timestamp', render: (r) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(r.created_at)}</span> },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Economy Ledger"
        title="Points Management"
        subtitle="Audit all platform point transactions, issue bonuses, or adjust balances atomically."
        actions={
          <>
            <Link to="/admin/settings" className="btn-secondary">
              <Settings className="h-4 w-4" /> Point Rules
            </Link>
            <button onClick={() => setOpen(true)} className="btn-primary">
              <Plus className="h-4 w-4" /> Adjust Points
            </button>
          </>
        }
      />

      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search student, description, reference..."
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
          <option value="">All Types</option>
          <option value="task_reward">Task Reward</option>
          <option value="reward_redemption">Reward Redemption</option>
          <option value="bonus">Bonus</option>
          <option value="admin_adjustment">Admin Adjustment</option>
          <option value="refund">Refund</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No point transactions yet" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="Record Points Adjustment" size="sm">
        <form onSubmit={handleAdjust} className="space-y-4">
          <div>
            <label className="label-text">Student</label>
            <select required className="input-field" value={form.student_id} onChange={(e) => setForm({ ...form, student_id: e.target.value })}>
              <option value="">Select student...</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.student_id_number}) — {s.points_balance} pts
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label-text">Type</label>
              <select className="input-field" value={form.transaction_type} onChange={(e) => setForm({ ...form, transaction_type: e.target.value })}>
                <option value="bonus">Bonus</option>
                <option value="admin_adjustment">Adjustment</option>
                <option value="refund">Refund</option>
              </select>
            </div>
            <div>
              <label className="label-text">Points Delta</label>
              <input type="number" required className="input-field" value={form.points_delta} onChange={(e) => setForm({ ...form, points_delta: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="label-text">Reason</label>
            <textarea required minLength={5} rows={3} className="input-field" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder="Explain the adjustment..." />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">
              <Coins className="h-4 w-4" /> Submit
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
