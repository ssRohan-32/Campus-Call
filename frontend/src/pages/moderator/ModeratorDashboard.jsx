import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckSquare,
  Clock,
  Flag,
  ShieldAlert,
  ArrowRight,
  History,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { api } from '../../api/client';
import { LoadingSpinner, PageHeader, StatCard, Badge } from '../../components/ui';
import { formatPoints, formatRelative, labelize } from '../../utils/format';

const COLORS = ['#0ea5e9', '#10b981', '#19376d', '#f59e0b', '#8b5cf6', '#f43f5e', '#94a3b8'];

export default function ModeratorDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/moderation/dashboard')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading moderation console..." />;
  const c = data?.counts || {};

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        eyebrow="Moderation Console"
        title="Moderator Dashboard"
        subtitle="Review pending tasks, verify student completion evidence, and safeguard campus integrity."
        actions={
          <Link to="/moderator/approvals" className="btn-primary">
            Review Pending ({c.pending_approvals || 0}) <ArrowRight className="h-4 w-4" />
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Pending Approvals" value={formatPoints(c.pending_approvals)} icon={Clock} tone="amber" subtitle="Awaiting review" />
        <StatCard label="Pending Verifications" value={formatPoints(c.pending_verifications)} icon={CheckSquare} tone="purple" subtitle="Completion proofs" />
        <StatCard label="Open Reports" value={formatPoints(c.open_reports)} icon={Flag} tone="rose" subtitle="Student reports" />
        <StatCard label="Flagged Tasks" value={formatPoints(c.flagged_tasks)} icon={ShieldAlert} tone="navy" subtitle={`${c.actions_last_7_days || 0} actions this week`} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="card p-5 lg:col-span-7">
          <h2 className="mb-4 text-base font-bold text-navy-900">Moderation Actions (Last 7 Days)</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.activity_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tickFormatter={(v) => v.slice(5)} fontSize={12} stroke="#64748b" />
                <YAxis allowDecimals={false} fontSize={12} stroke="#64748b" />
                <Tooltip />
                <Bar dataKey="actions" fill="#19376d" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5 lg:col-span-5">
          <h2 className="mb-4 text-base font-bold text-navy-900">Tasks by Status</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={(data?.status_breakdown || []).map((r) => ({ name: labelize(r.status), value: r.count }))}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={86}
                  paddingAngle={3}
                >
                  {(data?.status_breakdown || []).map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-base font-bold text-navy-900">
            <History className="h-4 w-4 text-skyaccent-600" /> Recent Moderation Actions
          </h2>
          <Link to="/moderator/history" className="text-xs font-semibold text-skyaccent-700 hover:underline">
            View full history →
          </Link>
        </div>
        <div className="divide-y divide-slate-100">
          {(data?.recent_actions || []).map((a) => (
            <div key={a.id} className="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="navy">{labelize(a.action_type)}</Badge>
                  <span className="text-sm font-semibold text-navy-900">{a.moderator_name}</span>
                  {a.task_title && <span className="truncate text-xs text-slate-500">on “{a.task_title}”</span>}
                </div>
                <p className="mt-1 text-xs text-slate-600">{a.reason}</p>
              </div>
              <span className="shrink-0 text-xs text-slate-400">{formatRelative(a.created_at)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
