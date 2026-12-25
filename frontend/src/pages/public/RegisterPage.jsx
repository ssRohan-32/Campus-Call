import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { BRACU_DEPARTMENTS } from '../../utils/constants';

export default function RegisterPage() {
  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: '',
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

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (form.password !== form.confirm_password) {
      setError('Passwords do not match.');
      return;
    }
    if (!form.academic_integrity_agreed) {
      setError('Please accept the Academic Integrity Policy to continue.');
      return;
    }
    setLoading(true);
    try {
      const user = await register({
        full_name: form.full_name,
        email: form.email,
        student_id_number: form.student_id_number,
        department: form.department,
        program: form.program,
        semester: form.semester,
        phone: form.phone,
        password: form.password,
        academic_integrity_agreed: form.academic_integrity_agreed,
      });
      toast.success(`Welcome to CampusCall, ${user.full_name}!`);
      navigate('/student/dashboard', { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="card p-7 sm:p-10">
        <div className="mb-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-skyaccent-50 px-3 py-1 text-xs font-semibold text-skyaccent-700">
            <ShieldCheck className="h-3.5 w-3.5" /> Exclusive to BRAC University
          </div>
          <h1 className="mt-3 text-2xl font-extrabold text-navy-900 sm:text-3xl">
            Create your student account
          </h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Already registered?{' '}
            <Link to="/login" className="font-semibold text-skyaccent-700 hover:underline">
              Log in
            </Link>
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
              <input
                required
                minLength={2}
                className="input-field"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="e.g., Ayesha Siddiqua"
              />
            </div>
            <div>
              <label className="label-text">BRACU Student ID</label>
              <input
                required
                className="input-field"
                value={form.student_id_number}
                onChange={(e) => setForm({ ...form, student_id_number: e.target.value })}
                placeholder="e.g., 23101099"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">BRAC University Email</label>
              <input
                type="email"
                required
                className="input-field"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="name@g.bracu.ac.bd"
              />
              <p className="mt-1 text-[11px] text-slate-400">Must end in @g.bracu.ac.bd or @bracu.ac.bd</p>
            </div>
            <div>
              <label className="label-text">Phone Number (Optional)</label>
              <input
                className="input-field"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="017XX-XXXXXX"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="label-text">Department</label>
              <select
                className="input-field"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
              >
                {BRACU_DEPARTMENTS.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Semester</label>
              <input
                className="input-field"
                value={form.semester}
                onChange={(e) => setForm({ ...form, semester: e.target.value })}
                placeholder="Spring 2026"
              />
            </div>
          </div>

          <div>
            <label className="label-text">Program</label>
            <input
              className="input-field"
              value={form.program}
              onChange={(e) => setForm({ ...form, program: e.target.value })}
              placeholder="e.g., B.Sc. in CSE, BBA, B.Arch"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">Password</label>
              <input
                type="password"
                required
                minLength={8}
                className="input-field"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                placeholder="Minimum 8 characters"
              />
            </div>
            <div>
              <label className="label-text">Confirm Password</label>
              <input
                type="password"
                required
                minLength={8}
                className="input-field"
                value={form.confirm_password}
                onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                placeholder="Re-enter password"
              />
            </div>
          </div>

          <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-sm text-slate-700">
            <input
              type="checkbox"
              className="mt-1 h-4 w-4 rounded border-slate-300 text-navy-800 focus:ring-skyaccent-500"
              checked={form.academic_integrity_agreed}
              onChange={(e) => setForm({ ...form, academic_integrity_agreed: e.target.checked })}
            />
            <span>
              I agree to the <strong className="text-navy-900">BRAC University Academic Integrity Policy</strong> and will only use CampusCall for legitimate peer learning support, campus collaboration, and community tasks.
            </span>
          </label>

          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            <UserPlus className="h-4 w-4" />
            {loading ? 'Creating account...' : 'Create Student Account'}
          </button>
        </form>
      </div>
    </div>
  );
}
