import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { LogIn, Shield, Eye, EyeOff, KeyRound, ArrowLeft, Smartphone, CheckCircle2, Copy, ArrowRight } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { DEMO_ACCOUNTS } from '../../utils/constants';
import { homeRouteForRole } from '../../utils/format';

export default function LoginPage() {
  const { login, verify2faLogin, verify2faEnrollment } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Step 2: 2FA verification or mandatory first-time enrollment state
  const [challengeId, setChallengeId] = useState(null);
  const [enrollData, setEnrollData] = useState(null);
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [enrolledUser, setEnrolledUser] = useState(null);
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
        setEnrollData(null);
        setChallengeId(res.challenge_id);
        setOtpCode('');
        setRecoveryCode('');
        toast.info('Password verified. Enter your authenticator code to finish signing in.');
      } else if (res.requires_2fa_enrollment) {
        setChallengeId(null);
        setEnrollData(res);
        setOtpCode('');
        toast.info('Two-factor authentication is mandatory. Scan the QR code to finish signing in.');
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

  const submitEnrollment = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await verify2faEnrollment(enrollData.challenge_id, otpCode.trim());
      setRecoveryCodes(res.recovery_codes || []);
      setEnrolledUser(res.user);
      setEnrollData(null);
      toast.success('Mandatory 2FA enabled! Save your recovery codes before continuing.');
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
                    setEnrollData(null);
                    setEnrolledUser(null);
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
          {enrolledUser ? (
            <div className="animate-fade-in text-center">
              <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-campusgreen-50 text-campusgreen-600">
                <CheckCircle2 className="h-8 w-8" />
              </div>
              <h2 className="text-xl font-bold text-navy-900">Save Your Recovery Codes</h2>
              <p className="mt-1.5 text-xs text-slate-600">
                Two-factor authentication is now enabled and mandatory for your account. Store these one-time codes safely (only HMAC-SHA256 hashes are saved in PostgreSQL).
              </p>
              <div className="my-5 grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 font-mono text-sm font-bold text-navy-900">
                {recoveryCodes.map((c) => (
                  <div key={c} className="rounded-lg bg-white px-3 py-2 ring-1 ring-slate-200">{c}</div>
                ))}
              </div>
              <div className="flex flex-wrap justify-center gap-3">
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard?.writeText(recoveryCodes.join('\n'));
                    toast.info('Copied all recovery codes.');
                  }}
                  className="btn-secondary"
                >
                  <Copy className="h-4 w-4" /> Copy Codes
                </button>
                <button type="button" onClick={() => finishLogin(enrolledUser)} className="btn-primary">
                  Continue to Dashboard <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          ) : enrollData ? (
            <div className="animate-fade-in">
              <button
                type="button"
                onClick={() => {
                  setEnrollData(null);
                  setError('');
                }}
                className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-navy-900"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Back to password step
              </button>

              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-skyaccent-50 text-skyaccent-700">
                  <Smartphone className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-xl font-bold text-navy-900">Mandatory 2FA Setup</h2>
                  <p className="text-xs text-slate-500">
                    Step 2 of 2 — Scan the QR code before any session is issued
                  </p>
                </div>
              </div>

              <div className="mt-5 flex flex-col items-center gap-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:flex-row">
                <img
                  src={enrollData.qr_code_data_uri}
                  alt="TOTP Authenticator QR Code"
                  className="h-36 w-36 rounded-xl border border-slate-200 bg-white p-1.5 shadow-sm"
                />
                <div className="min-w-0 flex-1 text-center sm:text-left">
                  <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">Manual Entry Secret</p>
                  <code className="mt-1 block break-all rounded-lg bg-white px-3 py-2 font-mono text-xs font-bold text-navy-900 ring-1 ring-slate-200">
                    {enrollData.secret_manual_entry}
                  </code>
                  <p className="mt-2 text-[11px] text-slate-500">
                    Encrypted in PostgreSQL with pure RSA-OAEP-2048.
                  </p>
                </div>
              </div>

              {error && (
                <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
                  {error}
                </div>
              )}

              <form onSubmit={submitEnrollment} className="mt-5 space-y-4">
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
                <button type="submit" disabled={loading || otpCode.length !== 6} className="btn-green w-full py-3">
                  {loading ? 'Verifying OTP...' : 'Enable 2FA & Sign In'}
                </button>
              </form>
            </div>
          ) : !challengeId ? (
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
