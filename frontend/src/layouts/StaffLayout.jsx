import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Clock,
  CheckSquare,
  Flag,
  ClipboardList,
  History,
  Users,
  Shield,
  Tags,
  Store,
  Gift,
  Coins,
  Activity,
  Settings,
  ShieldCheck,
  LogOut,
  Menu,
  X,
  Bell,
} from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import { Avatar, Badge } from '../components/ui';
import { useAuth } from '../context/AuthContext';

const MODERATOR_LINKS = [
  { to: '/moderator/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/moderator/approvals', label: 'Pending Approvals', icon: Clock },
  { to: '/moderator/verifications', label: 'Task Verification', icon: CheckSquare },
  { to: '/moderator/reports', label: 'Reported Tasks', icon: Flag },
  { to: '/moderator/tasks', label: 'Task Management', icon: ClipboardList },
  { to: '/moderator/history', label: 'Moderation History', icon: History },
  { to: '/moderator/security', label: 'Security & 2FA', icon: ShieldCheck },
];

const ADMIN_LINKS = [
  { to: '/admin/dashboard', label: 'Admin Dashboard', icon: LayoutDashboard },
  { to: '/admin/students', label: 'Student Management', icon: Users },
  { to: '/admin/moderators', label: 'Moderator Management', icon: Shield },
  { to: '/admin/tasks', label: 'Task Management', icon: ClipboardList },
  { to: '/admin/categories', label: 'Categories', icon: Tags },
  { to: '/admin/partners', label: 'Business Partners', icon: Store },
  { to: '/admin/rewards', label: 'Rewards Management', icon: Gift },
  { to: '/admin/points', label: 'Points Management', icon: Coins },
  { to: '/admin/security', label: 'Security & Crypto', icon: ShieldCheck },
  { to: '/admin/security-settings', label: 'My 2FA & Sessions', icon: Shield },
  { to: '/admin/activity-logs', label: 'Activity Logs', icon: Activity },
  { to: '/admin/settings', label: 'Platform Settings', icon: Settings },
];

export default function StaffLayout({ mode = 'moderator' }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, unreadNotifications, logout } = useAuth();
  const navigate = useNavigate();

  const isAdmin = mode === 'admin';
  const links = isAdmin ? ADMIN_LINKS : MODERATOR_LINKS;

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebar = (
    <div className="flex h-full flex-col bg-navy-950 text-slate-200">
      <div className="flex h-16 items-center justify-between border-b border-navy-800 px-5">
        <Link to={isAdmin ? '/admin/dashboard' : '/moderator/dashboard'}>
          <BrandLogo dark />
        </Link>
        <button
          onClick={() => setSidebarOpen(false)}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-navy-800 lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="px-4 pt-4">
        <div className="rounded-xl bg-navy-900/90 px-3 py-2 ring-1 ring-inset ring-navy-700/80">
          <p className="text-[10px] font-bold uppercase tracking-widest text-skyaccent-400">
            {isAdmin ? 'SuperAdmin Console' : 'Moderation Console'}
          </p>
          <p className="mt-0.5 text-xs text-slate-400">BRAC University Operations</p>
        </div>
      </div>

      <nav className="mt-4 flex-1 space-y-0.5 overflow-y-auto px-3 pb-4">
        {links.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition-colors ${
                  isActive
                    ? 'bg-skyaccent-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-navy-800/80 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {item.label}
            </NavLink>
          );
        })}

        {user?.role === 'superadmin' && (
          <div className="mt-4 border-t border-navy-800 pt-3">
            <Link
              to={isAdmin ? '/moderator/dashboard' : '/admin/dashboard'}
              onClick={() => setSidebarOpen(false)}
              className="flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold text-skyaccent-300 transition hover:bg-navy-800/80 hover:text-white"
            >
              <Shield className="h-4 w-4" />
              {isAdmin ? 'Switch to Moderator View' : 'Back to Admin Console'}
            </Link>
          </div>
        )}
      </nav>

      <div className="border-t border-navy-800 p-3">
        <div className="mb-2 flex items-center gap-3 px-2 py-1.5">
          <Avatar name={user?.full_name} size="sm" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-bold text-white">{user?.full_name}</p>
            <p className="truncate text-xs text-slate-400">{user?.email}</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-semibold text-rose-300 transition hover:bg-rose-500/15 hover:text-rose-200"
        >
          <LogOut className="h-4 w-4" /> Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 lg:fixed lg:inset-y-0 lg:block">{sidebar}</aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-navy-950/60" onClick={() => setSidebarOpen(false)} />
          <aside className="relative z-10 h-full w-72 max-w-[85vw] shadow-2xl">{sidebar}</aside>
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
            <Badge tone={isAdmin ? 'navy' : 'sky'}>
              {isAdmin ? 'SuperAdmin' : 'Moderator'}
            </Badge>
          </div>

          <div className="flex items-center gap-3">
            <Link to="/" className="text-xs font-semibold text-slate-500 hover:text-navy-900">
              Public Site
            </Link>
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">
              <Bell className="h-3.5 w-3.5" /> {unreadNotifications}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
