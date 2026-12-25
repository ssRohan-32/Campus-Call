import { useCallback, useEffect, useState } from 'react';
import { Plus, Edit3, Gift } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, DataTable, FileDropzone, LoadingSpinner, Modal, PageHeader, Pagination } from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

export default function RewardManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [partners, setPartners] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [imageFile, setImageFile] = useState(null);
  const [form, setForm] = useState({
    partner_id: '',
    name: '',
    description: '',
    required_points: 100,
    total_quantity: 25,
    available_quantity: 25,
    expiration_date: '',
    terms_and_conditions: '',
    is_featured: false,
    is_active: true,
  });

  const load = useCallback(() => {
    setLoading(true);
    api
      .get('/admin/rewards', { page, page_size: 12 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [page]);

  useEffect(() => {
    load();
    api.get('/admin/partners').then((d) => setPartners(d.items || [])).catch(() => {});
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setImageFile(null);
    setForm({
      partner_id: String(partners[0]?.id || ''),
      name: '',
      description: '',
      required_points: 100,
      total_quantity: 25,
      available_quantity: 25,
      expiration_date: '',
      terms_and_conditions: '',
      is_featured: false,
      is_active: true,
    });
    setOpen(true);
  };

  const openEdit = (r) => {
    setEditing(r);
    setImageFile(null);
    setForm({
      partner_id: String(r.partner?.id || ''),
      name: r.name,
      description: r.description,
      required_points: r.required_points,
      total_quantity: r.total_quantity,
      available_quantity: r.available_quantity,
      expiration_date: r.expiration_date || '',
      terms_and_conditions: r.terms_and_conditions || '',
      is_featured: Boolean(r.is_featured),
      is_active: Boolean(r.is_active),
    });
    setOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const fd = new FormData();
      Object.entries(form).forEach(([k, v]) => fd.append(k, String(v)));
      if (imageFile) fd.append('image', imageFile);

      if (editing) {
        await api.upload(`/admin/rewards/${editing.id}`, fd, 'PUT');
        toast.success('Reward updated.');
      } else {
        await api.upload('/admin/rewards', fd, 'POST');
        toast.success('Reward created.');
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
      header: 'Reward',
      render: (r) => (
        <div className="flex items-center gap-3">
          {r.image_url ? (
            <img src={r.image_url} alt={r.name} className="h-10 w-16 rounded-lg object-cover" />
          ) : (
            <div className="flex h-10 w-16 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
              <Gift className="h-4 w-4" />
            </div>
          )}
          <div>
            <p className="font-bold text-navy-900">{r.name}</p>
            <p className="text-xs text-slate-500">{r.partner?.name}</p>
          </div>
        </div>
      ),
    },
    { key: 'pts', header: 'Cost', render: (r) => <span className="font-bold text-campusgreen-700">{formatPoints(r.required_points)} pts</span> },
    { key: 'qty', header: 'Stock', render: (r) => <span className="text-xs font-semibold">{r.available_quantity} / {r.total_quantity}</span> },
    { key: 'exp', header: 'Expires', render: (r) => <span className="text-xs text-slate-500">{r.expiration_date ? formatDate(r.expiration_date) : 'No expiry'}</span> },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <div className="flex gap-1">
          <Badge tone={r.is_active ? 'green' : 'rose'}>{r.is_active ? 'Active' : 'Paused'}</Badge>
          {r.is_featured && <Badge tone="amber">Featured</Badge>}
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <button onClick={() => openEdit(r)} className="btn-secondary px-2.5 py-1.5 text-xs">
          <Edit3 className="h-3.5 w-3.5" /> Edit
        </button>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Rewards Catalog"
        title="Reward Management"
        subtitle="Create and manage vouchers, stock quantities, point costs, expiration dates, and terms."
        actions={
          <button onClick={openCreate} className="btn-primary" disabled={partners.length === 0}>
            <Plus className="h-4 w-4" /> Create Reward
          </button>
        }
      />

      {loading ? (
        <LoadingSpinner />
      ) : (
        <>
          <DataTable columns={columns} rows={items} emptyTitle="No rewards created yet" />
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title={editing ? 'Edit Reward Offer' : 'Create New Reward'} size="lg">
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="label-text">Partner Business</label>
              <select required className="input-field" value={form.partner_id} onChange={(e) => setForm({ ...form, partner_id: e.target.value })}>
                <option value="">Select partner</option>
                {partners.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Reward Name</label>
              <input required minLength={3} className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
          </div>

          <div>
            <label className="label-text">Description</label>
            <textarea required minLength={10} rows={3} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <label className="label-text">Required Points</label>
              <input type="number" required min={1} className="input-field" value={form.required_points} onChange={(e) => setForm({ ...form, required_points: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Total Qty</label>
              <input type="number" required min={1} className="input-field" value={form.total_quantity} onChange={(e) => setForm({ ...form, total_quantity: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Available Qty</label>
              <input type="number" required min={0} className="input-field" value={form.available_quantity} onChange={(e) => setForm({ ...form, available_quantity: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Expiry Date</label>
              <input type="date" className="input-field" value={form.expiration_date} onChange={(e) => setForm({ ...form, expiration_date: e.target.value })} />
            </div>
          </div>

          <div>
            <label className="label-text">Terms &amp; Conditions</label>
            <textarea rows={2} className="input-field" value={form.terms_and_conditions} onChange={(e) => setForm({ ...form, terms_and_conditions: e.target.value })} />
          </div>

          <FileDropzone
            file={imageFile}
            onFileChange={setImageFile}
            accept="image/*"
            label="Reward Image (Optional)"
            helper="PNG, JPG, WEBP, or GIF (max 5 MB)"
          />

          <div className="flex flex-wrap gap-6 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.is_featured} onChange={(e) => setForm({ ...form, is_featured: e.target.checked })} />
              Feature on homepage
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Active in marketplace
            </label>
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Reward</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
