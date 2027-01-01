import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Search,
  PlusCircle,
  ClipboardList,
  Briefcase,
  Gift,
  Ticket,
  Coins,
  Bell,
  Settings,
  ShieldCheck,
  LogOut,
  Menu,
  X,
  Award,
} from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import { Avatar } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { formatPoints } from '../utils/format';

const LINKS = [
  { to: '/student/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/student/tasks', label: 'Browse Tasks', icon: Search, end: true },
  { to: '/student/tasks/create', label: 'Create Task', icon: PlusCircle },
  { to: '/student/tasks/posted', label: 'My Posted Tasks', icon: ClipboardList },
  { to: '/student/tasks/accepted', label: 'My Accepted Tasks', icon: Briefcase },
  { to: '/student/rewards', label: 'Rewards Market', icon: Gift, end: true },
  { to: '/student/rewards/my', label: 'My Redemptions', icon: Ticket },
  { to: '/student/points', label: 'Points History', icon: Coins },
  { to: '/student/notifications', label: 'Notifications', icon: Bell, badge: true },
  { to: '/student/security', label: 'Security & 2FA', icon: ShieldCheck },
  { to: '/student/profile', label: 'Profile Settings', icon: Settings },
];

export default function StudentLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, unreadNotifications, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navContent = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
        <Link to="/" onClick={() => setSidebarOpen(false)}>
          <BrandLogo />
        </Link>
        <button
          onClick={() => setSidebarOpen(false)}
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="mx-3 mt-4 rounded-xl bg-gradient-to-br from-navy-900 to-navy-700 p-4 text-white">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-skyaccent-200">
            Points Balance
          </span>
          <Award className="h-4 w-4 text-campusgreen-200" />
        </div>
        <p className="mt-1 font-display text-2xl font-extrabold">
          {formatPoints(user?.profile?.points_balance || 0)}
          <span className="ml-1 text-xs font-semibold text-skyaccent-200">pts</span>
        </p>
        <Link
          to="/student/rewards"
          onClick={() => setSidebarOpen(false)}
          className="mt-2.5 inline-block text-xs font-semibold text-skyaccent-300 hover:text-white"
        >
          Redeem rewards →
        </Link>
      </div>

      <nav className="mt-4 flex-1 space-y-0.5 overflow-y-auto px-3 pb-4">
        {LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-semibold transition-colors ${
                  isActive
                    ? 'bg-skyaccent-50 text-navy-900 ring-1 ring-inset ring-skyaccent-200/80'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-navy-900'
                }`
              }
            >
              <span className="flex items-center gap-3">
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </span>
              {item.badge && unreadNotifications > 0 && (
                <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-rose-600 px-1.5 text-[10px] font-bold text-white">
                  {unreadNotifications > 9 ? '9+' : unreadNotifications}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-slate-100 p-3">
        <div className="mb-2 flex items-center gap-3 rounded-xl px-2 py-2">
          <Avatar name={user?.full_name} size="sm" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-bold text-navy-900">{user?.full_name}</p>
            <p className="truncate text-xs text-slate-500">{user?.profile?.student_id_number || user?.email}</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-semibold text-rose-600 transition hover:bg-rose-50"
        >
          <LogOut className="h-4 w-4" /> Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200/80 bg-white lg:fixed lg:inset-y-0 lg:block">
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-navy-950/50" onClick={() => setSidebarOpen(false)} />
          <aside className="relative z-10 h-full w-72 max-w-[85vw] bg-white shadow-2xl">
            {navContent}
          </aside>
        </div>
      )}

      <div className="flex flex-1 flex-col lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="hidden text-xs font-semibold uppercase tracking-wider text-slate-400 sm:inline">
              Student Portal · BRAC University
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              to="/student/tasks/create"
              className="btn-primary hidden px-3.5 py-2 text-xs sm:inline-flex"
            >
              <PlusCircle className="h-4 w-4" /> Post Task
            </Link>
            <Link
              to="/student/points"
              className="inline-flex items-center gap-1.5 rounded-full bg-campusgreen-50 px-3 py-1.5 text-xs font-bold text-campusgreen-700 ring-1 ring-inset ring-campusgreen-200"
            >
              <Award className="h-3.5 w-3.5" />
              {formatPoints(user?.profile?.points_balance || 0)} pts
            </Link>
            <Link
              to="/student/notifications"
              className="relative rounded-xl p-2 text-slate-600 transition hover:bg-slate-100"
              aria-label="Notifications"
            >
              <Bell className="h-5 w-5" />
              {unreadNotifications > 0 && (
                <span className="absolute right-1 top-1 h-2.5 w-2.5 rounded-full bg-rose-500 ring-2 ring-white" />
              )}
            </Link>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
