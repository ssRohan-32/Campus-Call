import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  ClipboardList,
  GraduationCap,
  HeartHandshake,
  Laptop,
  MapPin,
  Palette,
  Search,
  ShieldCheck,
  Sparkles,
  Store,
  Users,
} from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import TaskCard from '../../components/tasks/TaskCard';
import RewardCard from '../../components/rewards/RewardCard';
import { LoadingSpinner } from '../../components/ui';
import { formatPoints, homeRouteForRole } from '../../utils/format';

const ICON_MAP = {
  'graduation-cap': GraduationCap,
  'book-open': BookOpen,
  'map-pin': MapPin,
  search: Search,
  calendar: Calendar,
  laptop: Laptop,
  palette: Palette,
  'heart-handshake': HeartHandshake,
  'clipboard-list': ClipboardList,
};

const WORKFLOW_STEPS = [
  { num: '01', title: 'Post a Campus Task', desc: 'BRACU students submit helpful academic or non-academic tasks with points and deadlines.' },
  { num: '02', title: 'Moderator Approval', desc: 'Every task is reviewed against campus safety and academic integrity guidelines before going live.' },
  { num: '03', title: 'Accept & Complete', desc: 'A fellow student accepts the task, finishes it, and uploads proof of completion.' },
  { num: '04', title: 'Verify & Earn Points', desc: 'Moderators verify completion, credit points atomically, and students redeem partner offers.' },
];

export default function HomePage() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/public/home')
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const stats = data?.stats || {};

  return (
    <div>
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-navy-950 text-white">
        <div className="absolute inset-0 opacity-20">
          <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-skyaccent-500 blur-3xl" />
          <div className="absolute -left-24 bottom-0 h-72 w-72 rounded-full bg-campusgreen-500 blur-3xl" />
        </div>

        <div className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <div className="mb-5 inline-flex items-center gap-2 rounded-full bg-navy-800/90 px-3.5 py-1.5 text-xs font-semibold text-skyaccent-300 ring-1 ring-inset ring-skyaccent-400/30">
                <Sparkles className="h-3.5 w-3.5" />
                Exclusively for BRAC University Students
              </div>
              <h1 className="font-display text-4xl font-extrabold tracking-tight text-white sm:text-5xl lg:text-[54px] lg:leading-[1.08]">
                Help peers on campus.{' '}
                <span className="text-skyaccent-400">Earn real rewards.</span>
              </h1>
              <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
                CampusCall is BRAC University’s moderated task-sharing platform for peer tutoring,
                event support, tech setup, lost &amp; found, and volunteering. Every completed task
                earns verified points redeemable at cafés, bookstores, and partner shops near Merul Badda.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                {user ? (
                  <Link to={homeRouteForRole(user.role)} className="btn-accent px-6 py-3 text-sm">
                    Open My Dashboard <ArrowRight className="h-4 w-4" />
                  </Link>
                ) : (
                  <>
                    <Link to="/register" className="btn-accent px-6 py-3 text-sm">
                      Get Started Free <ArrowRight className="h-4 w-4" />
                    </Link>
                    <Link
                      to="/how-it-works"
                      className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/5 px-6 py-3 text-sm font-semibold text-white transition hover:bg-white/10"
                    >
                      How It Works
                    </Link>
                  </>
                )}
              </div>

              <div className="mt-10 grid max-w-xl grid-cols-3 gap-6 border-t border-navy-800 pt-6">
                <div>
                  <p className="font-display text-2xl font-extrabold text-white">
                    {formatPoints(stats.open_tasks || 0)}
                  </p>
                  <p className="text-xs font-medium text-slate-400">Open Campus Tasks</p>
                </div>
                <div>
                  <p className="font-display text-2xl font-extrabold text-campusgreen-200">
                    {formatPoints(stats.total_points_awarded || 0)}
                  </p>
                  <p className="text-xs font-medium text-slate-400">Points Awarded</p>
                </div>
                <div>
                  <p className="font-display text-2xl font-extrabold text-skyaccent-300">
                    {formatPoints(stats.partner_count || 0)}
                  </p>
                  <p className="text-xs font-medium text-slate-400">Local Partners</p>
                </div>
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="rounded-3xl border border-white/10 bg-white/5 p-6 backdrop-blur-sm">
                <div className="mb-4 flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-skyaccent-300">
                    Live Platform Snapshot
                  </span>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-campusgreen-500/20 px-2.5 py-0.5 text-[11px] font-bold text-campusgreen-200">
                    <span className="h-1.5 w-1.5 rounded-full bg-campusgreen-400" /> Verified
                  </span>
                </div>

                <div className="space-y-3">
                  {(data?.featured_tasks || []).slice(0, 3).map((task) => (
                    <Link
                      key={task.id}
                      to={user?.role === 'student' ? `/student/tasks/${task.id}` : '/login'}
                      className="block rounded-2xl border border-white/10 bg-navy-900/80 p-4 transition hover:border-skyaccent-400/50 hover:bg-navy-800/90"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-skyaccent-300">
                            {task.category?.name}
                          </p>
                          <p className="mt-1 truncate text-sm font-bold text-white">{task.title}</p>
                          <p className="mt-1 text-xs text-slate-400">{task.location_details}</p>
                        </div>
                        <span className="shrink-0 rounded-full bg-campusgreen-500/20 px-2.5 py-1 text-xs font-bold text-campusgreen-200">
                          +{task.reward_points} pts
                        </span>
                      </div>
                    </Link>
                  ))}
                  {!loading && (!data?.featured_tasks || data.featured_tasks.length === 0) && (
                    <p className="py-6 text-center text-sm text-slate-400">
                      New campus tasks are reviewed daily.
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {loading ? (
        <LoadingSpinner label="Loading campus highlights..." />
      ) : (
        <>
          {/* Categories */}
          <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="mb-8 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-skyaccent-600">
                  Task Categories
                </p>
                <h2 className="mt-1 text-2xl font-extrabold text-navy-900 sm:text-3xl">
                  Built for every corner of campus life
                </h2>
              </div>
              <Link
                to={user?.role === 'student' ? '/student/tasks' : '/register'}
                className="text-sm font-semibold text-skyaccent-700 hover:underline"
              >
                Explore all tasks →
              </Link>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {(data?.categories || []).map((cat) => {
                const Icon = ICON_MAP[cat.icon] || ClipboardList;
                return (
                  <Link
                    key={cat.id}
                    to={user?.role === 'student' ? `/student/tasks?category_id=${cat.id}` : '/login'}
                    className="card-hover flex items-start gap-4 p-5"
                  >
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-navy-50 text-navy-800">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <h3 className="text-sm font-bold text-navy-900">{cat.name}</h3>
                        {cat.is_academic && (
                          <span className="rounded bg-skyaccent-50 px-1.5 py-0.5 text-[10px] font-bold text-skyaccent-700">
                            Academic
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-slate-500 line-clamp-2">
                        {cat.description}
                      </p>
                      <p className="mt-2 text-xs font-semibold text-campusgreen-700">
                        {cat.min_points}–{cat.max_points} pts · {cat.open_task_count || 0} open
                      </p>
                    </div>
                  </Link>
                );
              })}
            </div>
          </section>

          {/* Featured Tasks */}
          <section className="border-y border-slate-200/70 bg-white">
            <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
              <div className="mb-8 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-skyaccent-600">
                    Featured Campus Tasks
                  </p>
                  <h2 className="mt-1 text-2xl font-extrabold text-navy-900 sm:text-3xl">
                    Ready for BRACU students right now
                  </h2>
                </div>
                <Link
                  to={user?.role === 'student' ? '/student/tasks' : '/register'}
                  className="btn-secondary"
                >
                  Browse Marketplace <ArrowRight className="h-4 w-4" />
                </Link>
              </div>

              <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
                {(data?.featured_tasks || []).map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                    to={user ? `/student/tasks/${task.id}` : '/login'}
                  />
                ))}
              </div>
            </div>
          </section>

          {/* How It Works */}
          <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="mx-auto mb-10 max-w-2xl text-center">
              <p className="text-xs font-bold uppercase tracking-wider text-skyaccent-600">
                Transparent Workflow
              </p>
              <h2 className="mt-1 text-2xl font-extrabold text-navy-900 sm:text-3xl">
                How CampusCall works
              </h2>
              <p className="mt-2 text-sm text-slate-600">
                Every task passes moderator checks before publication and before reward points are credited.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {WORKFLOW_STEPS.map((s) => (
                <div key={s.num} className="card p-6">
                  <span className="font-display text-3xl font-extrabold text-skyaccent-200">{s.num}</span>
                  <h3 className="mt-3 text-base font-bold text-navy-900">{s.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{s.desc}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Featured Rewards */}
          <section className="border-y border-slate-200/70 bg-white">
            <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
              <div className="mb-8 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-campusgreen-600">
                    Rewards Marketplace
                  </p>
                  <h2 className="mt-1 text-2xl font-extrabold text-navy-900 sm:text-3xl">
                    Turn your campus impact into student perks
                  </h2>
                </div>
                <Link to="/rewards" className="btn-secondary">
                  View All Rewards <ArrowRight className="h-4 w-4" />
                </Link>
              </div>

              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
                {(data?.featured_rewards || []).map((reward) => (
                  <RewardCard key={reward.id} reward={reward} previewOnly />
                ))}
              </div>
            </div>
          </section>

          {/* Benefits */}
          <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
              {[
                {
                  icon: ShieldCheck,
                  title: 'Academic Integrity First',
                  desc: 'Dedicated learning-support rules and moderator screening prevent graded-work outsourcing.',
                },
                {
                  icon: Award,
                  title: 'Verified Point Ledger',
                  desc: 'Atomic database transactions protect balances so every reward credit and redemption is recorded accurately.',
                },
                {
                  icon: Users,
                  title: 'Stronger Campus Community',
                  desc: 'Meet fellow CSE, EEE, BBA, and Architecture students while building practical collaboration skills.',
                },
              ].map((b) => (
                <div key={b.title} className="card p-6">
                  <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-campusgreen-50 text-campusgreen-700">
                    <b.icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-base font-bold text-navy-900">{b.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{b.desc}</p>
                </div>
              ))}
            </div>

            {/* Bottom CTA */}
            <div className="mt-14 overflow-hidden rounded-3xl bg-gradient-to-r from-navy-900 via-navy-800 to-skyaccent-700 px-6 py-12 text-center text-white sm:px-12">
              <h2 className="font-display text-2xl font-extrabold sm:text-3xl">
                Ready to join BRAC University’s task network?
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm text-skyaccent-100 sm:text-base">
                Register with your `@g.bracu.ac.bd` email and start with welcome bonus points configured by our campus team.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <Link to="/register" className="btn-green px-6 py-3">
                  Create Student Account
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-6 py-3 text-sm font-semibold text-white hover:bg-white/20"
                >
                  Log In
                </Link>
              </div>
              <div className="mt-5 flex flex-wrap justify-center gap-5 text-xs text-skyaccent-100">
                <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-campusgreen-300" /> Free for BRACU students</span>
                <span className="inline-flex items-center gap-1.5"><Store className="h-4 w-4 text-campusgreen-300" /> {stats.partner_count || 6} local business partners</span>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
