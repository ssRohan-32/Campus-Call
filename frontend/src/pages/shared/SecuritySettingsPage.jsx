import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ShieldCheck,
  Smartphone,
  KeyRound,
  Monitor,
  LogOut,
  Trash2,
  Copy,
  RefreshCw,
  Lock,
} from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Badge, ConfirmDialog, DataTable, LoadingSpinner, Modal, PageHeader } from '../../components/ui';
import { formatDateTime, formatPoints } from '../../utils/format';

export default function SecuritySettingsPage() {
  const { user, refreshMe, logoutAll } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [sessions, setSessions] = useState([]);
  const [loadingSessions, setLoadingSessions] = useState(true);

  // 2FA enrollment modal
  const [enrollData, setEnrollData] = useState(null);
  const [otp, setOtp] = useState('');
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [codesModal, setCodesModal] = useState(false);

  // Reauth modals
  const [disableModal, setDisableModal] = useState(false);
  const [regenModal, setRegenModal] = useState(false);
  const [password, setPassword] = useState('');
  const [logoutAllOpen, setLogoutAllOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadSessions = useCallback(() => {
    setLoadingSessions(true);
    api
      .get('/auth/sessions')
      .then((d) => setSessions(d.items || []))
      .finally(() => setLoadingSessions(false));
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const startEnroll = async () => {
    setBusy(true);
    try {
      const res = await api.post('/auth/2fa/enroll');
      setEnrollData(res);
      setOtp('');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const confirmEnroll = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.post('/auth/2fa/verify-enrollment', { otp_code: otp });
      setEnrollData(null);
      setRecoveryCodes(res.recovery_codes || []);
      setCodesModal(true);
      await refreshMe();
      toast.success('Two-factor authentication enabled!');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDisable = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post('/auth/2fa/disable', { current_password: password });
      setDisableModal(false);
      setPassword('');
      await refreshMe();
      toast.info('Two-factor authentication disabled.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleRegenCodes = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.post('/auth/2fa/recovery-codes/regenerate', { current_password: password });
      setRegenModal(false);
      setPassword('');
      setRecoveryCodes(res.recovery_codes || []);
      setCodesModal(true);
      await refreshMe();
      toast.success('Recovery codes regenerated.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const revokeOne = async (sid, isCurrent) => {
    try {
      await api.delete(`/auth/sessions/${sid}`);
      toast.info('Session revoked.');
      if (isCurrent) {
        navigate('/login', { replace: true });
      } else {
        loadSessions();
      }
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleLogoutAll = async () => {
    setBusy(true);
    try {
      await logoutAll();
      toast.info('Logged out from all devices.');
      navigate('/login', { replace: true });
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const sec = user?.security || {};

  const sessionColumns = [
    {
      key: 'device',
      header: 'Device / Agent',
      render: (s) => (
        <div className="max-w-xs">
          <div className="flex items-center gap-2">
            <Monitor className="h-4 w-4 text-navy-700 shrink-0" />
            <span className="truncate font-semibold text-navy-900">{s.user_agent}</span>
            {s.is_current && <Badge tone="green">Current</Badge>}
          </div>
          <p className="mt-0.5 font-mono text-[11px] text-slate-400">{s.session_id}</p>
        </div>
      ),
    },
    { key: 'ip', header: 'IP', render: (s) => <span className="text-xs text-slate-600">{s.ip_address}</span> },
    {
      key: 'key',
      header: 'ECDSA Key',
      render: (s) => (
        <span className="font-mono text-xs text-skyaccent-700">
          v{s.signing_key_version} ({s.signing_key_id})
        </span>
      ),
    },
    { key: 'last_used', header: 'Last Used', render: (s) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(s.last_used_at)}</span> },
    {
      key: 'action',
      header: 'Action',
      render: (s) => (
        <button
          onClick={() => revokeOne(s.session_id, s.is_current)}
          className="btn-secondary px-2.5 py-1.5 text-xs text-rose-600 hover:bg-rose-50"
        >
          <Trash2 className="h-3.5 w-3.5" /> Revoke
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        eyebrow="Account Protection"
        title="Security & Sessions"
        subtitle="Manage two-factor authentication, recovery codes, and active ECDSA-signed sessions."
        actions={
          <button onClick={() => setLogoutAllOpen(true)} className="btn-danger text-xs">
            <LogOut className="h-4 w-4" /> Logout All Devices
          </button>
        }
      />

      {/* Protection Summary */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="card p-5">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
            <Lock className="h-4 w-4 text-skyaccent-600" /> Password Hash
          </div>
          <p className="mt-2 font-bold text-navy-900">{sec.password_algo || 'PBKDF2-HMAC-SHA256'}</p>
          <p className="text-xs text-slate-500">{formatPoints(sec.password_iterations || 600000)} iterations + unique salt</p>
        </div>

        <div className="card p-5">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
            <ShieldCheck className="h-4 w-4 text-campusgreen-600" /> Identity Encryption
          </div>
          <p className="mt-2 font-bold text-navy-900">
            {sec.is_encrypted ? 'Hybrid Encrypted' : 'Pending Migration'}
          </p>
          <p className="text-xs text-slate-500">RSA-OAEP-2048 + AES-256-GCM + HMAC-SHA256</p>
        </div>

        <div className="card p-5">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
            <Smartphone className="h-4 w-4 text-navy-700" /> Two-Factor Auth (TOTP)
          </div>
          <div className="mt-2 flex items-center gap-2">
            <Badge tone={sec.totp_enabled ? 'green' : 'amber'}>
              {sec.totp_enabled ? 'Enabled' : 'Not Enabled'}
            </Badge>
            {sec.totp_enabled && (
              <span className="text-xs text-slate-500">{sec.recovery_codes_remaining} recovery codes left</span>
            )}
          </div>
        </div>
      </div>

      {/* 2FA Controls */}
      <div className="card p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-bold text-navy-900">
              <KeyRound className="h-5 w-5 text-skyaccent-600" /> Two-Factor Authentication (RFC 6238 TOTP)
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Protect logins with an authenticator app code. Your TOTP secret is encrypted in PostgreSQL and OTP replay is blocked.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {!sec.totp_enabled ? (
              <button onClick={startEnroll} disabled={busy} className="btn-green">
                <Smartphone className="h-4 w-4" /> Enable 2FA
              </button>
            ) : (
              <>
                <button onClick={() => { setPassword(''); setRegenModal(true); }} className="btn-secondary">
                  <RefreshCw className="h-4 w-4" /> Regenerate Codes
                </button>
                <button onClick={() => { setPassword(''); setDisableModal(true); }} className="btn-danger">
                  Disable 2FA
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Active Sessions */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-navy-900">Active Sessions</h2>
            <p className="text-xs text-slate-500">
              Signed with custom ECDSA-P256 tokens stored in HttpOnly cookies (never in localStorage).
            </p>
          </div>
        </div>
        {loadingSessions ? (
          <LoadingSpinner label="Loading sessions..." />
        ) : (
          <DataTable columns={sessionColumns} rows={sessions} keyField="session_id" emptyTitle="No active sessions" />
        )}
      </div>

      {/* Enable 2FA Modal */}
      <Modal
        open={Boolean(enrollData)}
        onClose={() => setEnrollData(null)}
        title="Enroll Authenticator App"
        subtitle="Scan the QR code below and enter the 6-digit OTP to activate 2FA."
      >
        {enrollData && (
          <form onSubmit={confirmEnroll} className="space-y-4">
            <div className="flex flex-col items-center gap-4 rounded-xl bg-slate-50 p-4 sm:flex-row">
              <img
                src={enrollData.qr_code_data_uri}
                alt="TOTP QR Code"
                className="h-40 w-40 rounded-lg border border-slate-200 bg-white p-1.5"
              />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-bold uppercase text-slate-500">Manual Key</p>
                <code className="mt-1 block break-all rounded-lg bg-white px-3 py-2 font-mono text-xs font-bold text-navy-900 ring-1 ring-slate-200">
                  {enrollData.secret_manual_entry}
                </code>
              </div>
            </div>
            <div>
              <label className="label-text">6-Digit OTP Code</label>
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
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEnrollData(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={busy || otp.length !== 6} className="btn-green">Verify &amp; Activate</button>
            </div>
          </form>
        )}
      </Modal>

      {/* Recovery Codes Display Modal */}
      <Modal open={codesModal} onClose={() => setCodesModal(false)} title="One-Time Recovery Codes" size="sm">
        <p className="text-xs text-slate-600">
          Store these codes somewhere safe. They are shown only once; PostgreSQL stores only their HMAC-SHA256 hashes.
        </p>
        <div className="my-4 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-3 font-mono text-sm font-bold text-navy-900">
          {recoveryCodes.map((c) => (
            <div key={c} className="rounded bg-white px-2.5 py-1.5 text-center ring-1 ring-slate-200">{c}</div>
          ))}
        </div>
        <div className="flex justify-end gap-2">
          <button
            onClick={() => {
              navigator.clipboard?.writeText(recoveryCodes.join('\n'));
              toast.info('Copied recovery codes.');
            }}
            className="btn-secondary"
          >
            <Copy className="h-4 w-4" /> Copy
          </button>
          <button onClick={() => setCodesModal(false)} className="btn-primary">Done</button>
        </div>
      </Modal>

      {/* Disable 2FA Modal */}
      <Modal open={disableModal} onClose={() => setDisableModal(false)} title="Disable Two-Factor Authentication" size="sm">
        <form onSubmit={handleDisable} className="space-y-4">
          <p className="text-sm text-slate-600">Confirm your password to disable 2FA on your account.</p>
          <input type="password" required className="input-field" placeholder="Current password" value={password} onChange={(e) => setPassword(e.target.value)} />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setDisableModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={busy} className="btn-danger">Disable 2FA</button>
          </div>
        </form>
      </Modal>

      {/* Regenerate Recovery Codes Modal */}
      <Modal open={regenModal} onClose={() => setRegenModal(false)} title="Regenerate Recovery Codes" size="sm">
        <form onSubmit={handleRegenCodes} className="space-y-4">
          <p className="text-sm text-slate-600">Existing unused recovery codes will be invalidated. Enter your password to continue.</p>
          <input type="password" required className="input-field" placeholder="Current password" value={password} onChange={(e) => setPassword(e.target.value)} />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setRegenModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={busy} className="btn-primary">Regenerate</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={logoutAllOpen}
        onClose={() => setLogoutAllOpen(false)}
        onConfirm={handleLogoutAll}
        loading={busy}
        tone="danger"
        title="Logout From All Devices?"
        confirmLabel="Revoke All Sessions"
        message="All active sessions across browsers and devices will be revoked immediately in PostgreSQL."
      />
    </div>
  );
}
