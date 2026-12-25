import { useCallback, useEffect, useState } from 'react';
import { Search, UserCheck, UserX, Coins } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, DataTable, LoadingSpinner, Modal, PageHeader, Pagination } from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

export default function StudentManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [adjustTarget, setAdjustTarget] = useState(null);
  const [adjustForm, setAdjustForm] = useState({ points_delta: 50, reason: '', transaction_type: 'admin_adjustment' });

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/admin/students', { search, status, page, page_size: 15 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, status, page]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleStatus = async (u) => {
    const next = u.status === 'active' ? 'suspended' : 'active';
    try {
      await api.put(`/admin/users/${u.id}/status`, {
        status: next,
        reason: next === 'suspended' ? 'Suspended by SuperAdmin.' : 'Reactivated by SuperAdmin.',
      });
      toast.success(`${u.full_name} is now ${next}.`);
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleAdjust = async (e) => {
    e.preventDefault();
    if (!adjustTarget) return;
    try {
      await api.post('/admin/points/adjust', {
        student_id: adjustTarget.id,
        points_delta: Number(adjustForm.points_delta),
        reason: adjustForm.reason,
        transaction_type: adjustForm.transaction_type,
      });
      toast.success(`Updated points balance for ${adjustTarget.full_name}.`);
      setAdjustTarget(null);
      setAdjustForm({ points_delta: 50, reason: '', transaction_type: 'admin_adjustment' });
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const columns = [
    {
      key: 'full_name',
      header: 'Student',
      render: (u) => (
        <div>
          <p className="font-bold text-navy-900">{u.full_name}</p>
          <p className="text-xs text-slate-500">{u.email}</p>
        </div>
      ),
    },
    {
      key: 'sid',
      header: 'ID / Dept',
      render: (u) => (
        <div>
          <p className="font-mono text-xs font-bold text-slate-800">{u.student_id_number}</p>
          <p className="text-xs text-slate-500">{u.department}</p>
        </div>
      ),
    },
    {
      key: 'points',
      header: 'Points Balance',
      render: (u) => (
        <div>
          <p className="font-bold text-campusgreen-700">{formatPoints(u.points_balance)} pts</p>
          <p className="text-[11px] text-slate-400">Earned {formatPoints(u.lifetime_points_earned)}</p>
        </div>
      ),
    },
    {
      key: 'tasks',
      header: 'Tasks',
      render: (u) => <span className="text-xs text-slate-600">{u.tasks_completed_count} done · {u.tasks_posted_count} posted</span>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (u) => <Badge tone={u.status === 'active' ? 'green' : 'rose'}>{u.status.toUpperCase()}</Badge>,
    },
    { key: 'joined', header: 'Joined', render: (u) => <span className="text-xs text-slate-500">{formatDate(u.created_at)}</span> },
    {
      key: 'actions',
      header: 'Actions',
      render: (u) => (
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setAdjustTarget(u)}
            className="btn-secondary px-2.5 py-1.5 text-xs"
            title="Adjust points"
          >
            <Coins className="h-3.5 w-3.5" /> Points
          </button>
          <button
            onClick={() => toggleStatus(u)}
            className={`btn-secondary px-2.5 py-1.5 text-xs ${u.status === 'active' ? 'text-rose-600' : 'text-campusgreen-700'}`}
          >
            {u.status === 'active' ? <><UserX className="h-3.5 w-3.5" /> Suspend</> : <><UserCheck className="h-3.5 w-3.5" /> Activate</>}
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="User Management"
        title="Student Management"
        subtitle="Manage registered BRAC University students, balances, and account status."
      />

      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search name, email, student ID, department..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field sm:w-44"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
        </select>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading students..." />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No students found" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      <Modal
        open={Boolean(adjustTarget)}
        onClose={() => setAdjustTarget(null)}
        title="Adjust Student Points"
        subtitle={adjustTarget ? `${adjustTarget.full_name} (Current: ${adjustTarget.points_balance} pts)` : ''}
        size="sm"
      >
        <form onSubmit={handleAdjust} className="space-y-4">
          <div>
            <label className="label-text">Transaction Type</label>
            <select
              className="input-field"
              value={adjustForm.transaction_type}
              onChange={(e) => setAdjustForm({ ...adjustForm, transaction_type: e.target.value })}
            >
              <option value="admin_adjustment">Admin Adjustment</option>
              <option value="bonus">Bonus Award</option>
              <option value="refund">Refund</option>
            </select>
          </div>
          <div>
            <label className="label-text">Points Delta (use negative to deduct)</label>
            <input
              type="number"
              required
              className="input-field"
              value={adjustForm.points_delta}
              onChange={(e) => setAdjustForm({ ...adjustForm, points_delta: e.target.value })}
            />
          </div>
          <div>
            <label className="label-text">Reason</label>
            <textarea
              required
              minLength={5}
              rows={3}
              className="input-field"
              placeholder="Document the reason for this balance change..."
              value={adjustForm.reason}
              onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setAdjustTarget(null)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Apply Adjustment</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
