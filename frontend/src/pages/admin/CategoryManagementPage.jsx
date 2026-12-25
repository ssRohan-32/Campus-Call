import { useEffect, useState } from 'react';
import { Plus, Edit3 } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, DataTable, LoadingSpinner, Modal, PageHeader } from '../../components/ui';

export default function CategoryManagementPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({
    name: '',
    description: '',
    icon: 'clipboard-list',
    is_academic: false,
    min_points: 10,
    max_points: 300,
    display_order: 0,
    is_active: true,
  });

  const load = () => {
    setLoading(true);
    api
      .get('/admin/categories')
      .then((d) => setItems(d.items || []))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({ name: '', description: '', icon: 'clipboard-list', is_academic: false, min_points: 10, max_points: 300, display_order: items.length + 1, is_active: true });
    setOpen(true);
  };

  const openEdit = (c) => {
    setEditing(c);
    setForm({
      name: c.name,
      description: c.description,
      icon: c.icon,
      is_academic: Boolean(c.is_academic),
      min_points: c.min_points,
      max_points: c.max_points,
      display_order: c.display_order,
      is_active: Boolean(c.is_active),
    });
    setOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/admin/categories/${editing.id}`, form);
        toast.success('Category updated.');
      } else {
        await api.post('/admin/categories', form);
        toast.success('Category created.');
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
      header: 'Category',
      render: (c) => (
        <div>
          <p className="font-bold text-navy-900">{c.name}</p>
          <p className="text-xs text-slate-500 max-w-sm truncate">{c.description}</p>
        </div>
      ),
    },
    { key: 'range', header: 'Points Range', render: (c) => <span className="font-semibold text-campusgreen-700">{c.min_points}–{c.max_points} pts</span> },
    { key: 'type', header: 'Integrity Flag', render: (c) => c.is_academic ? <Badge tone="sky">Academic</Badge> : <Badge tone="slate">General</Badge> },
    { key: 'count', header: 'Tasks', render: (c) => <span className="text-xs font-semibold">{c.task_count} ({c.open_task_count} open)</span> },
    { key: 'active', header: 'Status', render: (c) => <Badge tone={c.is_active ? 'green' : 'rose'}>{c.is_active ? 'Active' : 'Hidden'}</Badge> },
    {
      key: 'actions',
      header: 'Actions',
      render: (c) => (
        <button onClick={() => openEdit(c)} className="btn-secondary px-2.5 py-1.5 text-xs">
          <Edit3 className="h-3.5 w-3.5" /> Edit
        </button>
      ),
    },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Configuration"
        title="Task Categories"
        subtitle="Configure allowed point ranges, descriptions, and academic-integrity requirements."
        actions={
          <button onClick={openCreate} className="btn-primary">
            <Plus className="h-4 w-4" /> Add Category
          </button>
        }
      />

      {loading ? <LoadingSpinner /> : <DataTable columns={columns} rows={items} />}

      <Modal open={open} onClose={() => setOpen(false)} title={editing ? 'Edit Category' : 'Add Task Category'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="label-text">Category Name</label>
            <input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div>
            <label className="label-text">Description</label>
            <textarea rows={2} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="label-text">Min Points</label>
              <input type="number" required min={1} className="input-field" value={form.min_points} onChange={(e) => setForm({ ...form, min_points: Number(e.target.value) })} />
            </div>
            <div>
              <label className="label-text">Max Points</label>
              <input type="number" required min={1} className="input-field" value={form.max_points} onChange={(e) => setForm({ ...form, max_points: Number(e.target.value) })} />
            </div>
            <div>
              <label className="label-text">Order</label>
              <input type="number" className="input-field" value={form.display_order} onChange={(e) => setForm({ ...form, display_order: Number(e.target.value) })} />
            </div>
          </div>
          <div className="flex flex-wrap gap-6 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.is_academic} onChange={(e) => setForm({ ...form, is_academic: e.target.checked })} />
              Require Academic Integrity pledge
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Active category
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Category</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
