import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus, ShieldCheck, CheckCircle2, Copy, Smartphone, ArrowRight } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { BRACU_DEPARTMENTS } from '../../utils/constants';

export default function RegisterPage() {
  const { register, refreshMe } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [step, setStep] = useState('form'); // 'form' | 'enroll' | 'codes'
  const [form, setForm] = useState({
    full_name: '',
    username: '',
    email: '',
    student_id_number: '',
    department: 'Computer Science & Engineering',
    program: 'B.Sc. in CSE',
    semester: 'Spring 2026',
    phone: '',
    password: '',
    confirm_password: '',
    academic_integrity_agreed: false,
  });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const [enrollData, setEnrollData] = useState(null);
  const [otp, setOtp] = useState('');
  const [recoveryCodes, setRecoveryCodes] = useState([]);

  const pwChecks = [
    { label: '8+ characters', ok: form.password.length >= 8 },
    { label: 'Uppercase letter', ok: /[A-Z]/.test(form.password) },
    { label: 'Lowercase letter', ok: /[a-z]/.test(form.password) },
    { label: 'Number', ok: /\d/.test(form.password) },
    { label: 'Special character', ok: /[^A-Za-z0-9]/.test(form.password) },
  ];

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (form.password !== form.confirm_password) {
      setError('Passwords do not match.');
      return;
    }
    if (!pwChecks.every((c) => c.ok)) {
      setError('Please meet all password strength requirements.');
      return;
    }
    if (!form.academic_integrity_agreed) {
      setError('Please accept the Academic Integrity Policy to continue.');
      return;
    }
    setLoading(true);
    try {
      await register({
        full_name: form.full_name,
        username: form.username.trim() || undefined,
        email: form.email,
        student_id_number: form.student_id_number,
        department: form.department,
        program: form.program,
        semester: form.semester,
        phone: form.phone,
        password: form.password,
        academic_integrity_agreed: form.academic_integrity_agreed,
      });
      toast.success('Account created & PII encrypted! Set up Two-Factor Authentication next.');
      const enr = await api.post('/auth/2fa/enroll');
      setEnrollData(enr);
      setStep('enroll');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const verifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/2fa/verify-enrollment', { otp_code: otp });
      setRecoveryCodes(res.recovery_codes || []);
      await refreshMe();
      setStep('codes');
      toast.success('Two-Factor Authentication enabled!');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const copyAllCodes = () => {
    navigator.clipboard?.writeText(recoveryCodes.join('\n'));
    toast.info('Copied all recovery codes.');
  };

  if (step === 'enroll' && enrollData) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="card p-7 sm:p-10 animate-fade-in">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-skyaccent-50 text-skyaccent-700">
              <Smartphone className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-2xl font-extrabold text-navy-900">Set Up Two-Factor Authentication</h1>
              <p className="text-sm text-slate-500">Scan with Google Authenticator, Authy, or Microsoft Authenticator.</p>
            </div>
          </div>

          <div className="mt-6 flex flex-col items-center gap-5 rounded-2xl border border-slate-200 bg-slate-50 p-6 sm:flex-row">
            <img
              src={enrollData.qr_code_data_uri}
              alt="TOTP Authenticator QR Code"
              className="h-44 w-44 rounded-xl border border-slate-200 bg-white p-2 shadow-sm"
            />
            <div className="min-w-0 flex-1 text-center sm:text-left">
              <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Manual Entry Secret</p>
              <code className="mt-1 block break-all rounded-lg bg-white px-3 py-2 font-mono text-sm font-bold text-navy-900 ring-1 ring-slate-200">
                {enrollData.secret_manual_entry}
              </code>
              <p className="mt-2 text-xs text-slate-500">
                This secret is encrypted in PostgreSQL with pure from-scratch RSA-OAEP-2048.
              </p>
            </div>
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={verifyOtp} className="mt-6 space-y-4">
            <div>
              <label className="label-text">Enter First 6-Digit OTP to Confirm</label>
              <input
                required
                maxLength={6}
                inputMode="numeric"
                className="input-field text-center font-mono text-xl font-bold tracking-[0.35em]"
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                placeholder="000000"
              />
            </div>
            <div className="flex flex-wrap justify-between gap-3">
              <button type="button" onClick={() => navigate('/student/dashboard', { replace: true })} className="btn-secondary">
                Skip for Now
              </button>
              <button type="submit" disabled={loading || otp.length !== 6} className="btn-green">
                {loading ? 'Verifying...' : 'Verify & Enable 2FA'}
              </button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  if (step === 'codes') {
    return (
      <div className="mx-auto max-w-xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="card p-8 text-center animate-fade-in">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-campusgreen-50 text-campusgreen-600">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <h1 className="text-2xl font-extrabold text-navy-900">Save Your Recovery Codes</h1>
          <p className="mt-2 text-sm text-slate-600">
            Each code works once if you lose your authenticator device. Only HMAC-SHA256 hashes are stored in PostgreSQL.
          </p>

          <div className="my-6 grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 font-mono text-sm font-bold text-navy-900">
            {recoveryCodes.map((c) => (
              <div key={c} className="rounded-lg bg-white px-3 py-2 ring-1 ring-slate-200">{c}</div>
            ))}
          </div>

          <div className="flex flex-wrap justify-center gap-3">
            <button onClick={copyAllCodes} className="btn-secondary">
              <Copy className="h-4 w-4" /> Copy All Codes
            </button>
            <button onClick={() => navigate('/student/dashboard', { replace: true })} className="btn-primary">
              Go to Student Dashboard <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="card p-7 sm:p-10">
        <div className="mb-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-skyaccent-50 px-3 py-1 text-xs font-semibold text-skyaccent-700">
            <ShieldCheck className="h-3.5 w-3.5" /> RSA-OAEP-2048 Encrypted Registration · BRAC University
          </div>
          <h1 className="mt-3 text-2xl font-extrabold text-navy-900 sm:text-3xl">
            Create your student account
          </h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Already registered?{' '}
            <Link to="/login" className="font-semibold text-skyaccent-700 hover:underline">Log in</Link>
          </p>
        </div>

        {error && (
          <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">Full Name</label>
              <input required minLength={2} className="input-field" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="e.g., Ayesha Siddiqua" />
            </div>
            <div>
              <label className="label-text">Username (Optional)</label>
              <input className="input-field" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} placeholder="e.g., ayesha.s" />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">BRAC University Email</label>
              <input type="email" required className="input-field" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="name@g.bracu.ac.bd" />
              <p className="mt-1 text-[11px] text-slate-400">Encrypted via pure RSA-OAEP-2048; HMAC-SHA256 blind-indexed for login</p>
            </div>
            <div>
              <label className="label-text">BRACU Student ID</label>
              <input required className="input-field" value={form.student_id_number} onChange={(e) => setForm({ ...form, student_id_number: e.target.value })} placeholder="e.g., 23101099" />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="label-text">Phone (Optional)</label>
              <input className="input-field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="017XX-XXXXXX" />
            </div>
            <div>
              <label className="label-text">Department</label>
              <select className="input-field" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                {BRACU_DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="label-text">Semester</label>
              <input className="input-field" value={form.semester} onChange={(e) => setForm({ ...form, semester: e.target.value })} placeholder="Spring 2026" />
            </div>
          </div>

          <div>
            <label className="label-text">Program</label>
            <input className="input-field" value={form.program} onChange={(e) => setForm({ ...form, program: e.target.value })} placeholder="e.g., B.Sc. in CSE, BBA, B.Arch" />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">Password</label>
              <input type="password" required minLength={8} className="input-field" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Strong password" />
            </div>
            <div>
              <label className="label-text">Confirm Password</label>
              <input type="password" required minLength={8} className="input-field" value={form.confirm_password} onChange={(e) => setForm({ ...form, confirm_password: e.target.value })} placeholder="Re-enter password" />
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {pwChecks.map((c) => (
              <span
                key={c.label}
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${
                  c.ok
                    ? 'bg-campusgreen-50 text-campusgreen-700 ring-campusgreen-200'
                    : 'bg-slate-50 text-slate-400 ring-slate-200'
                }`}
              >
                <CheckCircle2 className="h-3 w-3" /> {c.label}
              </span>
            ))}
          </div>

          <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-sm text-slate-700">
            <input type="checkbox" className="mt-1 h-4 w-4 rounded border-slate-300 text-navy-800" checked={form.academic_integrity_agreed} onChange={(e) => setForm({ ...form, academic_integrity_agreed: e.target.checked })} />
            <span>
              I agree to the <strong className="text-navy-900">BRAC University Academic Integrity Policy</strong> and will only use CampusCall for legitimate peer learning support and community tasks.
            </span>
          </label>

          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            <UserPlus className="h-4 w-4" />
            {loading ? 'Encrypting & hashing (PBKDF2 600k)...' : 'Create Student Account'}
          </button>
        </form>
      </div>
    </div>
  );
}
