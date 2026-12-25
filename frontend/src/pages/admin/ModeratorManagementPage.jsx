import { useCallback, useEffect, useState } from 'react';
import { Plus, UserCheck, UserX, Edit3 } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, DataTable, LoadingSpinner, Modal, PageHeader, Pagination } from '../../components/ui';
import { formatDate } from '../../utils/format';

export default function ModeratorManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ full_name: '', email: '', phone: '', password: '' });

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/admin/moderators', { page, page_size: 15 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setForm({ full_name: '', email: '', phone: '', password: '' });
    setModalOpen(true);
  };

  const openEdit = (m) => {
    setEditing(m);
    setForm({ full_name: m.full_name, email: m.email, phone: m.phone || '', password: '' });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/admin/moderators/${editing.id}`, {
          full_name: form.full_name,
          phone: form.phone,
          ...(form.password ? { new_password: form.password } : {}),
        });
        toast.success('Moderator account updated.');
      } else {
        await api.post('/admin/moderators', form);
        toast.success('Moderator account created.');
      }
      setModalOpen(false);
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const toggleStatus = async (m) => {
    const next = m.status === 'active' ? 'suspended' : 'active';
    try {
      await api.put(`/admin/users/${m.id}/status`, { status: next });
      toast.success(`Moderator status set to ${next}.`);
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const columns = [
    {
      key: 'name',
      header: 'Moderator',
      render: (m) => (
        <div>
          <p className="font-bold text-navy-900">{m.full_name}</p>
          <p className="text-xs text-slate-500">{m.email}</p>
        </div>
      ),
    },
    { key: 'phone', header: 'Phone', render: (m) => <span className="text-xs text-slate-600">{m.phone || '—'}</span> },
    { key: 'actions_count', header: 'Reviews Logged', render: (m) => <span className="font-bold text-navy-800">{m.moderation_actions_count}</span> },
    { key: 'status', header: 'Status', render: (m) => <Badge tone={m.status === 'active' ? 'green' : 'rose'}>{m.status.toUpperCase()}</Badge> },
    { key: 'created', header: 'Added', render: (m) => <span className="text-xs text-slate-500">{formatDate(m.created_at)}</span> },
    {
      key: 'actions',
      header: 'Actions',
      render: (m) => (
        <div className="flex items-center gap-1.5">
          <button onClick={() => openEdit(m)} className="btn-secondary px-2.5 py-1.5 text-xs">
            <Edit3 className="h-3.5 w-3.5" /> Edit
          </button>
          <button
            onClick={() => toggleStatus(m)}
            className={`btn-secondary px-2.5 py-1.5 text-xs ${m.status === 'active' ? 'text-rose-600' : 'text-campusgreen-700'}`}
          >
            {m.status === 'active' ? <><UserX className="h-3.5 w-3.5" /> Suspend</> : <><UserCheck className="h-3.5 w-3.5" /> Activate</>}
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Access Control"
        title="Moderator Management"
        subtitle="Create, update, suspend, or reactivate CampusCall moderation accounts."
        actions={
          <button onClick={openCreate} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Moderator
          </button>
        }
      />

      {loading ? (
        <LoadingSpinner label="Loading moderators..." />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No moderators found" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? 'Edit Moderator' : 'Create Moderator Account'}
        size="sm"
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="label-text">Full Name</label>
            <input
              required
              minLength={2}
              className="input-field"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            />
          </div>
          {!editing && (
            <div>
              <label className="label-text">Email</label>
              <input
                type="email"
                required
                className="input-field"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
          )}
          <div>
            <label className="label-text">Phone (Optional)</label>
            <input
              className="input-field"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
          </div>
          <div>
            <label className="label-text">{editing ? 'New Password (leave blank to keep)' : 'Temporary Password'}</label>
            <input
              type="password"
              required={!editing}
              minLength={8}
              className="input-field"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="Minimum 8 characters"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">{editing ? 'Save Changes' : 'Create Account'}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
