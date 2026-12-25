import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { Menu, X, ArrowRight, ShieldCheck, Mail, MapPin } from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import { useAuth } from '../context/AuthContext';
import { homeRouteForRole } from '../utils/format';

const NAV_LINKS = [
  { to: '/', label: 'Home', end: true },
  { to: '/how-it-works', label: 'How It Works' },
  { to: '/rewards', label: 'Rewards' },
  { to: '/about', label: 'About' },
  { to: '/contact', label: 'Contact' },
];

export default function PublicLayout() {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="shrink-0">
            <BrandLogo />
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            {NAV_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors ${
                    isActive
                      ? 'bg-navy-50 text-navy-900'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-navy-900'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-2.5 md:flex">
            {user ? (
              <Link to={homeRouteForRole(user.role)} className="btn-primary">
                Go to Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary">
                  Log In
                </Link>
                <Link to="/register" className="btn-primary">
                  Join CampusCall
                </Link>
              </>
            )}
          </div>

          <button
            onClick={() => setOpen((v) => !v)}
            className="rounded-lg p-2 text-slate-700 hover:bg-slate-100 md:hidden"
            aria-label="Toggle navigation menu"
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {open && (
          <div className="border-t border-slate-200 bg-white px-4 py-4 md:hidden">
            <nav className="flex flex-col gap-1">
              {NAV_LINKS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `rounded-lg px-3.5 py-2.5 text-sm font-semibold ${
                      isActive ? 'bg-navy-50 text-navy-900' : 'text-slate-600 hover:bg-slate-50'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
            <div className="mt-4 flex flex-col gap-2 border-t border-slate-100 pt-4">
              {user ? (
                <Link to={homeRouteForRole(user.role)} onClick={() => setOpen(false)} className="btn-primary w-full">
                  Go to Dashboard
                </Link>
              ) : (
                <>
                  <Link to="/login" onClick={() => setOpen(false)} className="btn-secondary w-full">
                    Log In
                  </Link>
                  <Link to="/register" onClick={() => setOpen(false)} className="btn-primary w-full">
                    Join CampusCall
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="mt-auto border-t border-navy-800 bg-navy-950 text-slate-300">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
            <div className="md:col-span-2">
              <BrandLogo dark />
              <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-400">
                Exclusively for BRAC University students. Share campus tasks, support peer learning
                with integrity, earn verified reward points, and redeem offers from trusted local partners.
              </p>
              <div className="mt-4 inline-flex items-center gap-2 rounded-full bg-navy-900 px-3 py-1.5 text-xs font-medium text-campusgreen-200 ring-1 ring-inset ring-campusgreen-500/30">
                <ShieldCheck className="h-3.5 w-3.5 text-campusgreen-500" />
                Moderated & Academic-Integrity Protected
              </div>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-white">Platform</h4>
              <ul className="mt-3.5 space-y-2.5 text-sm">
                <li><Link to="/how-it-works" className="text-slate-400 hover:text-skyaccent-400">How It Works</Link></li>
                <li><Link to="/rewards" className="text-slate-400 hover:text-skyaccent-400">Rewards Preview</Link></li>
                <li><Link to="/about" className="text-slate-400 hover:text-skyaccent-400">About CampusCall</Link></li>
                <li><Link to="/contact" className="text-slate-400 hover:text-skyaccent-400">Contact Support</Link></li>
              </ul>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-white">Campus Info</h4>
              <ul className="mt-3.5 space-y-2.5 text-sm text-slate-400">
                <li className="flex items-start gap-2">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-skyaccent-400" />
                  <span>Kha 224 Bir Uttam Rafiqul Islam Ave, Merul Badda, Dhaka 1212</span>
                </li>
                <li className="flex items-center gap-2">
                  <Mail className="h-4 w-4 shrink-0 text-skyaccent-400" />
                  <span>support@campuscall.bracu.edu</span>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-10 flex flex-col items-center justify-between gap-2 border-t border-navy-800/80 pt-6 text-xs text-slate-500 sm:flex-row">
            <p>© {new Date().getFullYear()} CampusCall · BRAC University Student Initiative</p>
            <p>Peer collaboration · Verified rewards · Community trust</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
