import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Award,
  Briefcase,
  CheckCircle2,
  Clock,
  PlusCircle,
  Search,
  ArrowRight,
  Activity,
} from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import TaskCard from '../../components/tasks/TaskCard';
import RewardCard from '../../components/rewards/RewardCard';
import { LoadingSpinner, PageHeader, StatCard } from '../../components/ui';
import { formatPoints, formatRelative } from '../../utils/format';

export default function StudentDashboard() {
  const { user, refreshMe } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    refreshMe();
    api
      .get('/users/dashboard')
      .then(setData)
      .finally(() => setLoading(false));
  }, [refreshMe]);

  if (loading) return <LoadingSpinner label="Loading your campus dashboard..." />;

  const points = data?.points || {};
  const counts = data?.counts || {};

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        eyebrow="Student Dashboard"
        title={`Welcome back, ${user?.full_name?.split(' ')[0] || 'Student'}`}
        subtitle={`${user?.profile?.department || 'BRAC University'} · Student ID ${user?.profile?.student_id_number || ''}`}
        actions={
          <>
            <Link to="/student/tasks" className="btn-secondary">
              <Search className="h-4 w-4" /> Browse Tasks
            </Link>
            <Link to="/student/tasks/create" className="btn-primary">
              <PlusCircle className="h-4 w-4" /> Create Task
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Available Points"
          value={formatPoints(points.points_balance || 0)}
          subtitle={`${formatPoints(points.lifetime_points_earned || 0)} lifetime earned`}
          icon={Award}
          tone="green"
        />
        <StatCard
          label="Active Tasks"
          value={formatPoints(counts.active_accepted || 0)}
          subtitle="Accepted & in progress"
          icon={Briefcase}
          tone="sky"
        />
        <StatCard
          label="Completed Tasks"
          value={formatPoints(points.tasks_completed_count || 0)}
          subtitle={`${formatPoints(points.total_points_redeemed || 0)} pts redeemed`}
          icon={CheckCircle2}
          tone="navy"
        />
        <StatCard
          label="Pending Approvals"
          value={formatPoints(counts.pending_approvals || 0)}
          subtitle={`${formatPoints(counts.open_posted || 0)} open posted tasks`}
          icon={Clock}
          tone="amber"
        />
      </div>

      {/* Recommended Tasks */}
      <section>
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-navy-900">Recommended Campus Tasks</h2>
            <p className="text-xs text-slate-500">Approved open tasks with top rewards</p>
          </div>
          <Link to="/student/tasks" className="text-sm font-semibold text-skyaccent-700 hover:underline">
            View all <ArrowRight className="inline h-3.5 w-3.5" />
          </Link>
        </div>
        {data?.recommended_tasks?.length > 0 ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {data.recommended_tasks.map((task) => (
              <TaskCard key={task.id} task={task} />
            ))}
          </div>
        ) : (
          <div className="card p-8 text-center text-sm text-slate-500">
            No open tasks available to accept right now. Check back soon!
          </div>
        )}
      </section>

      {/* Two-column: Recent Activity & Recent Transactions */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-navy-900">
              <Activity className="h-4 w-4 text-skyaccent-600" /> Recent Activity
            </h2>
            <Link to="/student/notifications" className="text-xs font-semibold text-skyaccent-700 hover:underline">
              Notifications ({counts.unread_notifications || 0} new)
            </Link>
          </div>
          <div className="divide-y divide-slate-100">
            {(data?.recent_activities || []).map((a) => (
              <div key={a.id} className="flex items-start justify-between gap-3 py-3">
                <p className="text-sm text-slate-700">{a.summary}</p>
                <span className="shrink-0 text-xs text-slate-400">{formatRelative(a.created_at)}</span>
              </div>
            ))}
            {(!data?.recent_activities || data.recent_activities.length === 0) && (
              <p className="py-6 text-center text-sm text-slate-400">No recent activity yet.</p>
            )}
          </div>
        </div>

        <div className="card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-navy-900">
              <Award className="h-4 w-4 text-campusgreen-600" /> Latest Points Ledger
            </h2>
            <Link to="/student/points" className="text-xs font-semibold text-skyaccent-700 hover:underline">
              Full history →
            </Link>
          </div>
          <div className="divide-y divide-slate-100">
            {(data?.recent_transactions || []).map((tx) => (
              <div key={tx.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-800">{tx.description}</p>
                  <p className="text-xs text-slate-400">{tx.reference_code} · {formatRelative(tx.created_at)}</p>
                </div>
                <span
                  className={`shrink-0 text-sm font-bold ${
                    tx.points_delta > 0 ? 'text-campusgreen-600' : 'text-rose-600'
                  }`}
                >
                  {tx.points_delta > 0 ? `+${tx.points_delta}` : tx.points_delta} pts
                </span>
              </div>
            ))}
            {(!data?.recent_transactions || data.recent_transactions.length === 0) && (
              <p className="py-6 text-center text-sm text-slate-400">No transactions recorded yet.</p>
            )}
          </div>
        </div>
      </div>

      {/* Available Rewards */}
      <section>
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-navy-900">Available Rewards</h2>
            <p className="text-xs text-slate-500">Redeem vouchers from BRAC University area partners</p>
          </div>
          <Link to="/student/rewards" className="text-sm font-semibold text-campusgreen-700 hover:underline">
            Open marketplace →
          </Link>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {(data?.available_rewards || []).map((reward) => (
            <Link key={reward.id} to="/student/rewards" className="block">
              <RewardCard reward={reward} previewOnly />
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
