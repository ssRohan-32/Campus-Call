import { useEffect, useState } from 'react';
import { Plus, Edit3, Store } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, DataTable, LoadingSpinner, Modal, PageHeader } from '../../components/ui';

export default function PartnerManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({
    name: '',
    category: 'Café & Dining',
    description: '',
    address: '',
    contact_email: '',
    contact_phone: '',
    website_url: '',
    is_active: true,
  });

  const load = () => {
    setLoading(true);
    api
      .get('/admin/partners')
      .then((d) => setItems(d.items || []))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({ name: '', category: 'Café & Dining', description: '', address: '', contact_email: '', contact_phone: '', website_url: '', is_active: true });
    setOpen(true);
  };

  const openEdit = (p) => {
    setEditing(p);
    setForm({
      name: p.name,
      category: p.category,
      description: p.description || '',
      address: p.address || '',
      contact_email: p.contact_email || '',
      contact_phone: p.contact_phone || '',
      website_url: p.website_url || '',
      is_active: Boolean(p.is_active),
    });
    setOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/admin/partners/${editing.id}`, form);
        toast.success('Partner updated.');
      } else {
        await api.post('/admin/partners', form);
        toast.success('Partner added.');
      }
      setOpen(false);
      load();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const columns = [
    {
      key: 'name',
      header: 'Business Partner',
      render: (p) => (
        <div className="flex items-center gap-3">
          {p.logo_url ? (
            <img src={p.logo_url} alt={p.name} className="h-9 w-9 rounded-lg object-cover" />
          ) : (
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
              <Store className="h-4 w-4" />
            </div>
          )}
          <div>
            <p className="font-bold text-navy-900">{p.name}</p>
            <p className="text-xs text-slate-500">{p.category}</p>
          </div>
        </div>
      ),
    },
    { key: 'address', header: 'Address', render: (p) => <span className="text-xs text-slate-600">{p.address || '—'}</span> },
    { key: 'contact', header: 'Contact', render: (p) => <span className="text-xs text-slate-600">{p.contact_email || p.contact_phone || '—'}</span> },
    { key: 'rewards', header: 'Rewards', render: (p) => <span className="font-semibold text-navy-800">{p.active_reward_count} active / {p.reward_count}</span> },
    { key: 'status', header: 'Status', render: (p) => <Badge tone={p.is_active ? 'green' : 'rose'}>{p.is_active ? 'Active' : 'Inactive'}</Badge> },
    {
      key: 'actions',
      header: 'Actions',
      render: (p) => (
        <button onClick={() => openEdit(p)} className="btn-secondary px-2.5 py-1.5 text-xs">
          <Edit3 className="h-3.5 w-3.5" /> Edit
        </button>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Partnerships"
        title="Partnered Businesses"
        subtitle="Manage cafés, bookstores, print shops, and local sponsors providing CampusCall rewards."
        actions={
          <button onClick={openCreate} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Partner
          </button>
        }
      />

      {loading ? <LoadingSpinner /> : <DataTable columns={columns} rows={items} />}

      <Modal open={open} onClose={() => setOpen(false)} title={editing ? 'Edit Business Partner' : 'Add Business Partner'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-text">Business Name</label>
              <input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Category</label>
              <input required className="input-field" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} placeholder="Café & Dining" />
            </div>
          </div>
          <div>
            <label className="label-text">Description</label>
            <textarea rows={2} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div>
            <label className="label-text">Address</label>
            <input className="input-field" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-text">Contact Email</label>
              <input type="email" className="input-field" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Contact Phone</label>
              <input className="input-field" value={form.contact_phone} onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
            Active partner (rewards visible to students)
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Partner</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
