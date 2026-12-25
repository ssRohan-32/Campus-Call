import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Users,
  ClipboardList,
  CheckCircle2,
  Coins,
  Gift,
  Flag,
  Store,
  Shield,
  ArrowRight,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
} from 'recharts';
import { api } from '../../api/client';
import { Badge, LoadingSpinner, PageHeader, StatCard } from '../../components/ui';
import { formatPoints, formatRelative, labelize } from '../../utils/format';

export default function AdminDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/admin/dashboard')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading platform overview..." />;
  const s = data?.stats || {};

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        eyebrow="SuperAdmin Console"
        title="Platform Dashboard"
        subtitle="Real-time statistics across BRAC University students, tasks, rewards, and moderation."
        actions={
          <Link to="/admin/rewards" className="btn-primary">
            Manage Rewards <ArrowRight className="h-4 w-4" />
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Registered Students" value={formatPoints(s.total_students)} subtitle={`${s.active_students} active`} icon={Users} tone="navy" />
        <StatCard label="Total Tasks" value={formatPoints(s.total_tasks)} subtitle={`${s.open_tasks} open · ${s.pending_tasks} pending`} icon={ClipboardList} tone="sky" />
        <StatCard label="Completed Tasks" value={formatPoints(s.completed_tasks)} subtitle={`${s.pending_verifications} awaiting verify`} icon={CheckCircle2} tone="green" />
        <StatCard label="Points Issued" value={formatPoints(s.total_points_issued)} subtitle={`${formatPoints(s.total_points_redeemed)} redeemed`} icon={Coins} tone="amber" />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Moderators" value={formatPoints(s.total_moderators)} icon={Shield} tone="sky" />
        <StatCard label="Active Partners" value={formatPoints(s.active_partners)} icon={Store} tone="navy" />
        <StatCard label="Reward Redemptions" value={formatPoints(s.total_redemptions)} subtitle={`${s.active_rewards} active offers`} icon={Gift} tone="green" />
        <StatCard label="Open Reports" value={formatPoints(s.open_reports)} subtitle={`${s.new_messages} new contact msgs`} icon={Flag} tone="rose" />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="card p-5 lg:col-span-7">
          <h2 className="mb-4 text-base font-bold text-navy-900">14-Day Platform Activity Trend</h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.activity_trend || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tickFormatter={(v) => v.slice(5)} fontSize={12} stroke="#64748b" />
                <YAxis allowDecimals={false} fontSize={12} stroke="#64748b" />
                <Tooltip />
                <Area type="monotone" dataKey="tasks_created" name="Tasks Created" stroke="#19376d" fill="#b8cde5" fillOpacity={0.5} strokeWidth={2} />
                <Area type="monotone" dataKey="tasks_completed" name="Tasks Completed" stroke="#10b981" fill="#a7f3d0" fillOpacity={0.4} strokeWidth={2} />
                <Area type="monotone" dataKey="redemptions" name="Redemptions" stroke="#0ea5e9" fill="#bae6fd" fillOpacity={0.4} strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5 lg:col-span-5">
          <h2 className="mb-4 text-base font-bold text-navy-900">Tasks by Category</h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={(data?.tasks_by_category || []).slice(0, 7)}
                layout="vertical"
                margin={{ left: 16 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} fontSize={12} stroke="#64748b" />
                <YAxis type="category" dataKey="name" width={115} fontSize={11} stroke="#475569" />
                <Tooltip />
                <Bar dataKey="count" fill="#0ea5e9" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-bold text-navy-900">Recent Platform Events</h2>
          <Link to="/admin/activity-logs" className="text-xs font-semibold text-skyaccent-700 hover:underline">
            All activity logs →
          </Link>
        </div>
        <div className="divide-y divide-slate-100">
          {(data?.recent_logs || []).map((log) => (
            <div key={log.id} className="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="navy">{labelize(log.action)}</Badge>
                  <span className="text-xs font-semibold text-slate-500">{log.actor_name}</span>
                </div>
                <p className="mt-0.5 text-sm text-slate-700">{log.summary}</p>
              </div>
              <span className="shrink-0 text-xs text-slate-400">{formatRelative(log.created_at)}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
