import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { LogIn, Shield, Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { DEMO_ACCOUNTS } from '../../utils/constants';
import { homeRouteForRole } from '../../utils/format';

export default function LoginPage() {
  const { login } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const submitLogin = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const user = await login(email.trim(), password);
      toast.success(`Welcome back, ${user.full_name}!`);
      const target = location.state?.from;
      if (target && !target.startsWith('/login') && !target.startsWith('/register')) {
        navigate(target, { replace: true });
      } else {
        navigate(homeRouteForRole(user.role), { replace: true });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-5xl items-center px-4 py-12 sm:px-6 lg:px-8">
      <div className="grid w-full grid-cols-1 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-soft lg:grid-cols-12">
        <div className="bg-navy-950 p-8 text-white sm:p-10 lg:col-span-5">
          <div className="inline-flex items-center gap-2 rounded-full bg-navy-800 px-3 py-1 text-xs font-semibold text-skyaccent-300">
            <Shield className="h-3.5 w-3.5" /> BRAC University Portal
          </div>
          <h1 className="mt-5 font-display text-3xl font-extrabold tracking-tight">
            Sign in to CampusCall
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-300">
            Access your student tasks, moderation queues, or platform administration tools securely.
          </p>

          <div className="mt-8 rounded-2xl border border-navy-800 bg-navy-900/80 p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-skyaccent-300">
              Demo Accounts (Click to Fill)
            </p>
            <div className="mt-3 space-y-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword(acc.pass);
                    setError('');
                  }}
                  className="w-full rounded-xl border border-navy-700/80 bg-navy-950/60 px-3 py-2 text-left transition hover:border-skyaccent-400/60 hover:bg-navy-800/80"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">{acc.role}</span>
                    <span className="text-[11px] text-skyaccent-300">{acc.note}</span>
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-slate-400">{acc.email}</p>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="p-8 sm:p-10 lg:col-span-7">
          <h2 className="text-xl font-bold text-navy-900">Account Login</h2>
          <p className="mt-1 text-sm text-slate-500">
            Don’t have a student account yet?{' '}
            <Link to="/register" className="font-semibold text-skyaccent-700 hover:underline">
              Register here
            </Link>
          </p>

          {error && (
            <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={submitLogin} className="mt-6 space-y-4">
            <div>
              <label className="label-text">University / Staff Email</label>
              <input
                type="email"
                required
                className="input-field"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@g.bracu.ac.bd"
                autoComplete="email"
              />
            </div>

            <div>
              <label className="label-text">Password</label>
              <div className="relative">
                <input
                  type={showPw ? 'text' : 'password'}
                  required
                  className="input-field pr-10"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label="Toggle password visibility"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={loading} className="btn-primary w-full py-3">
              <LogIn className="h-4 w-4" />
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
