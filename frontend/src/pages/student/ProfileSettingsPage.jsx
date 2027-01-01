import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Save, Lock } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Avatar, PageHeader } from '../../components/ui';
import { BRACU_DEPARTMENTS } from '../../utils/constants';

export default function ProfileSettingsPage() {
  const { user, refreshMe, logout } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
    department: user?.profile?.department || BRACU_DEPARTMENTS[0],
    program: user?.profile?.program || '',
    semester: user?.profile?.semester || '',
    bio: user?.profile?.bio || '',
    skills: (user?.profile?.skills || []).join(', '),
  });
  const [savingProfile, setSavingProfile] = useState(false);

  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '', confirm: '' });
  const [savingPw, setSavingPw] = useState(false);

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await api.put('/auth/profile', profileForm);
      await refreshMe();
      toast.success('Profile updated successfully.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePwSave = async (e) => {
    e.preventDefault();
    if (pwForm.new_password !== pwForm.confirm) {
      toast.error('New passwords do not match.');
      return;
    }
    setSavingPw(true);
    try {
      await api.put('/auth/password', {
        current_password: pwForm.current_password,
        new_password: pwForm.new_password,
      });
      setPwForm({ current_password: '', new_password: '', confirm: '' });
      toast.success('Password updated! Please sign in again with your new password.');
      await logout();
      navigate('/login', { replace: true });
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 animate-fade-in">
      <PageHeader
        eyebrow="Account"
        title="Profile Settings"
        subtitle="Keep your BRAC University student details and skills up to date."
      />

      <div className="card p-6 sm:p-8">
        <div className="mb-6 flex items-center gap-4 border-b border-slate-100 pb-6">
          <Avatar name={user?.full_name} size="lg" />
          <div>
            <h2 className="text-xl font-bold text-navy-900">{user?.full_name}</h2>
            <p className="text-sm text-slate-500">{user?.email}</p>
            <p className="text-xs font-semibold text-skyaccent-700">
              Student ID: {user?.profile?.student_id_number}
            </p>
          </div>
        </div>

        <form onSubmit={handleProfileSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">Full Name</label>
              <input
                required
                className="input-field"
                value={profileForm.full_name}
                onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
              />
            </div>
            <div>
              <label className="label-text">Phone Number</label>
              <input
                className="input-field"
                value={profileForm.phone}
                onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="label-text">Department</label>
              <select
                className="input-field"
                value={profileForm.department}
                onChange={(e) => setProfileForm({ ...profileForm, department: e.target.value })}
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
                value={profileForm.semester}
                onChange={(e) => setProfileForm({ ...profileForm, semester: e.target.value })}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label-text">Program</label>
              <input
                className="input-field"
                value={profileForm.program}
                onChange={(e) => setProfileForm({ ...profileForm, program: e.target.value })}
              />
            </div>
            <div>
              <label className="label-text">Skills (comma-separated)</label>
              <input
                className="input-field"
                placeholder="Python, Figma, Circuit Analysis"
                value={profileForm.skills}
                onChange={(e) => setProfileForm({ ...profileForm, skills: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label className="label-text">Short Bio</label>
            <textarea
              rows={3}
              className="input-field"
              value={profileForm.bio}
              onChange={(e) => setProfileForm({ ...profileForm, bio: e.target.value })}
            />
          </div>

          <div className="flex justify-end">
            <button type="submit" disabled={savingProfile} className="btn-primary">
              <Save className="h-4 w-4" /> {savingProfile ? 'Saving...' : 'Save Profile'}
            </button>
          </div>
        </form>
      </div>

      <div className="card p-6 sm:p-8">
        <h3 className="mb-4 flex items-center gap-2 text-lg font-bold text-navy-900">
          <Lock className="h-5 w-5 text-navy-700" /> Change Password
        </h3>
        <form onSubmit={handlePwSave} className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="label-text">Current Password</label>
            <input
              type="password"
              required
              className="input-field"
              value={pwForm.current_password}
              onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
            />
          </div>
          <div>
            <label className="label-text">New Password</label>
            <input
              type="password"
              required
              minLength={8}
              className="input-field"
              value={pwForm.new_password}
              onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
            />
          </div>
          <div>
            <label className="label-text">Confirm Password</label>
            <input
              type="password"
              required
              minLength={8}
              className="input-field"
              value={pwForm.confirm}
              onChange={(e) => setPwForm({ ...pwForm, confirm: e.target.value })}
            />
          </div>
          <div className="sm:col-span-3 flex justify-end">
            <button type="submit" disabled={savingPw} className="btn-secondary">
              {savingPw ? 'Updating...' : 'Update Password'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
