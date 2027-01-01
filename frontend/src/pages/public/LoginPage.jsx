import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { LogIn, Shield, Eye, EyeOff, KeyRound, ArrowLeft, Smartphone } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { DEMO_ACCOUNTS } from '../../utils/constants';
import { homeRouteForRole } from '../../utils/format';

export default function LoginPage() {
  const { login, verify2faLogin } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Step 2: 2FA verification state
  const [challengeId, setChallengeId] = useState(null);
  const [useRecovery, setUseRecovery] = useState(false);
  const [otpCode, setOtpCode] = useState('');
  const [recoveryCode, setRecoveryCode] = useState('');

  const finishLogin = (user) => {
    toast.success(`Welcome back, ${user.full_name}!`);
    const target = location.state?.from;
    if (target && !target.startsWith('/login') && !target.startsWith('/register')) {
      navigate(target, { replace: true });
    } else {
      navigate(homeRouteForRole(user.role), { replace: true });
    }
  };

  const submitLogin = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await login(email.trim(), password);
      if (res.requires_2fa) {
        setChallengeId(res.challenge_id);
        setOtpCode('');
        setRecoveryCode('');
        toast.info('Password verified. Enter your authenticator code to finish signing in.');
      } else {
        finishLogin(res.user);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const submit2FA = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const user = await verify2faLogin(challengeId, {
        otpCode: useRecovery ? undefined : otpCode.trim(),
        recoveryCode: useRecovery ? recoveryCode.trim() : undefined,
      });
      finishLogin(user);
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
            <Shield className="h-3.5 w-3.5" /> Cryptographically Secured
          </div>
          <h1 className="mt-5 font-display text-3xl font-extrabold tracking-tight">
            Sign in to CampusCall
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-300">
            Protected with blind-indexed login lookup, custom PBKDF2-HMAC-SHA256 (600,000 iterations),
            TOTP 2FA, and ECDSA-P256 signed HttpOnly cookie sessions.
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
                    setChallengeId(null);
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
          {!challengeId ? (
            <>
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
                  <label className="label-text">University Email or Username</label>
                  <input
                    type="text"
                    required
                    className="input-field"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@g.bracu.ac.bd or username"
                    autoComplete="username"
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
                  {loading ? 'Verifying PBKDF2 password...' : 'Sign In'}
                </button>
              </form>
            </>
          ) : (
            <div className="animate-fade-in">
              <button
                type="button"
                onClick={() => {
                  setChallengeId(null);
                  setError('');
                }}
                className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-navy-900"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Back to password step
              </button>

              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-skyaccent-50 text-skyaccent-700">
                  {useRecovery ? <KeyRound className="h-5 w-5" /> : <Smartphone className="h-5 w-5" />}
                </div>
                <div>
                  <h2 className="text-xl font-bold text-navy-900">Two-Factor Verification</h2>
                  <p className="text-xs text-slate-500">
                    Step 2 of 2 — Session is not issued until this factor is verified
                  </p>
                </div>
              </div>

              {error && (
                <div className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
                  {error}
                </div>
              )}

              <form onSubmit={submit2FA} className="mt-6 space-y-4">
                {!useRecovery ? (
                  <div>
                    <label className="label-text">6-Digit Authenticator Code (TOTP)</label>
                    <input
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      required
                      autoFocus
                      className="input-field text-center font-mono text-2xl font-bold tracking-[0.4em]"
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                      placeholder="000000"
                    />
                  </div>
                ) : (
                  <div>
                    <label className="label-text">One-Time Recovery Code</label>
                    <input
                      type="text"
                      required
                      autoFocus
                      className="input-field text-center font-mono text-lg font-bold tracking-wider uppercase"
                      value={recoveryCode}
                      onChange={(e) => setRecoveryCode(e.target.value.toUpperCase())}
                      placeholder="XXXX-XXXX"
                    />
                  </div>
                )}

                <button type="submit" disabled={loading} className="btn-green w-full py-3">
                  {loading ? 'Verifying second factor...' : 'Verify & Issue Secure Session'}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setUseRecovery((v) => !v);
                    setError('');
                  }}
                  className="w-full text-center text-xs font-semibold text-skyaccent-700 hover:underline"
                >
                  {useRecovery ? 'Use 6-digit authenticator app code instead' : 'Lost your device? Use a recovery code'}
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
