import { useEffect, useState } from 'react';
import { Save, Mail } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, LoadingSpinner, PageHeader } from '../../components/ui';
import { formatDateTime, labelize } from '../../utils/format';

export default function PlatformSettingsPage() {
  const toast = useToast();
  const [settings, setSettings] = useState([]);
  const [values, setValues] = useState({});
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [sRes, mRes] = await Promise.all([
        api.get('/admin/settings'),
        api.get('/admin/messages'),
      ]);
      const list = sRes.items || [];
      setSettings(list);
      const map = {};
      list.forEach((s) => {
        map[s.setting_key] = s.setting_value;
      });
      setValues(map);
      setMessages(mRes.items || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put('/admin/settings', { settings: values });
      toast.success('Platform settings saved and active immediately.');
      load();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  const markMessage = async (id, status) => {
    await api.put(`/admin/messages/${id}/status`, { status });
    load();
  };

  if (loading) return <LoadingSpinner label="Loading platform configuration..." />;

  const grouped = settings.reduce((acc, item) => {
    acc[item.category] = acc[item.category] || [];
    acc[item.category].push(item);
    return acc;
  }, {});

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        eyebrow="System Configuration"
        title="Platform Settings & Rules"
        subtitle="Control point rules, welcome bonuses, moderation toggles, and student access settings."
      />

      <form onSubmit={handleSave} className="space-y-6">
        {Object.entries(grouped).map(([category, list]) => (
          <div key={category} className="card p-6">
            <h2 className="mb-4 text-base font-bold capitalize text-navy-900">
              {labelize(category)} Settings
            </h2>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {list.map((s) => (
                <div key={s.setting_key} className={s.setting_key.includes('notice') ? 'md:col-span-2' : ''}>
                  <label className="label-text">{labelize(s.setting_key)}</label>
                  {s.value_type === 'boolean' ? (
                    <select
                      className="input-field"
                      value={values[s.setting_key] || 'false'}
                      onChange={(e) => setValues({ ...values, [s.setting_key]: e.target.value })}
                    >
                      <option value="true">Enabled</option>
                      <option value="false">Disabled</option>
                    </select>
                  ) : s.value_type === 'number' ? (
                    <input
                      type="number"
                      min={0}
                      className="input-field"
                      value={values[s.setting_key] ?? ''}
                      onChange={(e) => setValues({ ...values, [s.setting_key]: e.target.value })}
                    />
                  ) : s.setting_key.includes('notice') ? (
                    <textarea
                      rows={3}
                      className="input-field"
                      value={values[s.setting_key] ?? ''}
                      onChange={(e) => setValues({ ...values, [s.setting_key]: e.target.value })}
                    />
                  ) : (
                    <input
                      type="text"
                      className="input-field"
                      value={values[s.setting_key] ?? ''}
                      onChange={(e) => setValues({ ...values, [s.setting_key]: e.target.value })}
                    />
                  )}
                  <p className="mt-1 text-xs text-slate-400">{s.description}</p>
                </div>
              ))}
            </div>
          </div>
        ))}

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary px-6">
            <Save className="h-4 w-4" /> {saving ? 'Saving...' : 'Save All Settings'}
          </button>
        </div>
      </form>

      {/* Contact Messages Inbox */}
      <div className="card p-6">
        <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-navy-900">
          <Mail className="h-5 w-5 text-skyaccent-600" /> Contact Form Inquiries ({messages.length})
        </h2>
        <div className="divide-y divide-slate-100">
          {messages.map((m) => (
            <div key={m.id} className="flex flex-col justify-between gap-3 py-4 sm:flex-row sm:items-start">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={m.status === 'new' ? 'sky' : 'slate'}>{m.status.toUpperCase()}</Badge>
                  <span className="font-bold text-navy-900">{m.subject}</span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {m.full_name} ({m.email}) · {formatDateTime(m.created_at)}
                </p>
                <p className="mt-2 text-sm text-slate-700">{m.message}</p>
              </div>
              {m.status === 'new' && (
                <button
                  onClick={() => markMessage(m.id, 'reviewed')}
                  className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
                >
                  Mark Reviewed
                </button>
              )}
            </div>
          ))}
          {messages.length === 0 && (
            <p className="py-6 text-center text-sm text-slate-400">No contact inquiries yet.</p>
          )}
        </div>
      </div>
    </div>
  );
}
