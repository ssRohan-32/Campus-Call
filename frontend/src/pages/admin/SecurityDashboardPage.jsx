import { useCallback, useEffect, useState } from 'react';
import {
  ShieldCheck,
  Key,
  RefreshCw,
  AlertTriangle,
  Database,
  Play,
  Lock,
  Activity,
  Users,
  FileLock2,
} from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import {
  Badge,
  ConfirmDialog,
  DataTable,
  LoadingSpinner,
  PageHeader,
  Pagination,
  StatCard,
} from '../../components/ui';
import { formatDateTime, formatPoints, labelize } from '../../utils/format';

export default function SecurityDashboardPage() {
  const toast = useToast();
  const [overview, setOverview] = useState(null);
  const [ciphertext, setCiphertext] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditPagination, setAuditPagination] = useState(null);
  const [auditPage, setAuditPage] = useState(1);
  const [auditOutcome, setAuditOutcome] = useState('');
  const [loading, setLoading] = useState(true);

  const [rotateTarget, setRotateTarget] = useState(null);
  const [rotating, setRotating] = useState(false);

  const [demoResult, setDemoResult] = useState(null);
  const [demoTitle, setDemoTitle] = useState('');
  const [demoBusy, setDemoBusy] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, ct, al] = await Promise.all([
        api.get('/security/overview'),
        api.get('/security/ciphertext-sample'),
        api.get('/security/audit-logs', { outcome: auditOutcome, page: auditPage, page_size: 15 }),
      ]);
      setOverview(ov);
      setCiphertext(ct);
      setAuditLogs(al.items || []);
      setAuditPagination(al.pagination);
    } finally {
      setLoading(false);
    }
  }, [auditOutcome, auditPage]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleRotate = async () => {
    if (!rotateTarget) return;
    setRotating(true);
    try {
      const res = await api.post('/security/keys/rotate', {
        purpose: rotateTarget,
        notes: 'Rotated via SuperAdmin Security Dashboard',
      });
      toast.success(`Rotated ${rotateTarget} → v${res.new_version} (${res.records_reencrypted} records re-encrypted & verified).`);
      setRotateTarget(null);
      loadAll();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setRotating(false);
    }
  };

  const runDemo = async (endpoint, label, payload = {}) => {
    setDemoBusy(true);
    setDemoTitle(label);
    try {
      const res = await api.post(endpoint, payload);
      setDemoResult(res);
      if (endpoint.includes('hmac-tamper')) {
        loadAll();
      }
      toast.success(`${label} completed live on backend!`);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setDemoBusy(false);
    }
  };

  if (loading && !overview) return <LoadingSpinner label="Loading cryptographic security dashboard..." />;
  const s = overview?.stats || {};

  const keyColumns = [
    { key: 'purpose', header: 'Purpose', render: (k) => <span className="font-bold text-navy-900">{labelize(k.purpose)}</span> },
    { key: 'key_id', header: 'Key ID', render: (k) => <span className="font-mono text-xs text-slate-700">{k.key_id}</span> },
    { key: 'algorithm', header: 'Algorithm', render: (k) => <Badge tone="sky">{k.algorithm}</Badge> },
    { key: 'version', header: 'Ver', render: (k) => <span className="font-bold">v{k.version}</span> },
    { key: 'fp', header: 'Public Metadata', render: (k) => <span className="font-mono text-[11px] text-slate-500">{k.public_fingerprint}</span> },
    { key: 'kek', header: 'KEK Protection', render: (k) => <span className="font-mono text-[11px] text-navy-700">{k.kek_protection || 'RSA-OAEP-2048-KEK'}</span> },
    { key: 'records', header: 'Records', render: (k) => <span className="text-xs font-semibold">{formatPoints(k.record_count)}</span> },
    { key: 'status', header: 'Status', render: (k) => <Badge tone={k.status === 'active' ? 'green' : 'slate'}>{k.status.toUpperCase()}</Badge> },
    {
      key: 'rotate',
      header: 'Action',
      render: (k) =>
        k.status === 'active' ? (
          <button
            onClick={() => setRotateTarget(k.purpose)}
            className="btn-secondary px-2.5 py-1.5 text-xs text-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Rotate
          </button>
        ) : (
          <span className="text-xs text-slate-400">Retired</span>
        ),
    },
  ];

  const auditColumns = [
    { key: 'event', header: 'Event', render: (e) => <Badge tone={e.severity === 'critical' ? 'rose' : e.severity === 'warning' ? 'amber' : 'navy'}>{labelize(e.event_type)}</Badge> },
    { key: 'outcome', header: 'Outcome', render: (e) => <Badge tone={e.outcome === 'success' ? 'green' : e.outcome === 'blocked' ? 'rose' : 'amber'}>{e.outcome.toUpperCase()}</Badge> },
    { key: 'user', header: 'User ID', render: (e) => <span className="text-xs text-slate-600">{e.user_id ?? '—'}</span> },
    { key: 'meta', header: 'Metadata (Sanitized)', render: (e) => <code className="block max-w-sm truncate text-[11px] text-slate-500">{JSON.stringify(e.metadata)}</code> },
    { key: 'time', header: 'Timestamp', render: (e) => <span className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(e.created_at)}</span> },
  ];

  return (
    <div className="space-y-8 animate-fade-in">
      <PageHeader
        eyebrow="Cryptography & Security Operations"
        title="Security Overview"
        subtitle="Key metadata (no private keys exposed), rotation history, database ciphertext inspection, and audit logs."
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="2FA Enabled Users" value={formatPoints(s.totp_enabled_users)} subtitle={`of ${s.total_secured_users || 0} secured accounts`} icon={ShieldCheck} tone="green" />
        <StatCard label="Active Sessions" value={formatPoints(s.active_sessions)} subtitle="ECDSA-P256 signed cookies" icon={Users} tone="sky" />
        <StatCard label="Auth Failures (7d)" value={formatPoints(s.auth_failures_7d)} subtitle={`${s.unauthorized_attempts_7d || 0} RBAC blocks`} icon={AlertTriangle} tone="amber" />
        <StatCard label="Integrity Failures (30d)" value={formatPoints(s.integrity_failures_30d)} subtitle="HMAC-SHA256 checks" icon={Lock} tone="rose" />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <StatCard label="Encrypted Field Envelopes" value={formatPoints(s.total_encrypted_records)} subtitle="RSA-OAEP-2048 & ECC ElGamal P-256" icon={Database} tone="navy" />
        <StatCard label="Encrypted Uploaded Files" value={formatPoints(s.total_encrypted_files)} subtitle="Chunked RSA-OAEP-2048 behind auth endpoint" icon={FileLock2} tone="sky" />
      </div>

      {/* Cryptographic Keys Metadata */}
      <div>
        <div className="mb-3">
          <h2 className="flex items-center gap-2 text-lg font-bold text-navy-900">
            <Key className="h-5 w-5 text-skyaccent-600" /> Cryptographic Keys (Metadata Only)
          </h2>
          <p className="text-xs text-slate-500">
            Private keys are encrypted at rest with an external asymmetric RSA-2048 KEK keypair in .env (zero symmetric encryption) and are never returned by APIs.{' '}
            <a href="/api/security/keys/public" target="_blank" rel="noreferrer" className="font-semibold text-skyaccent-700 hover:underline">
              View Public Key Distribution API
            </a>
          </p>
        </div>
        <DataTable columns={keyColumns} rows={overview?.keys || []} keyField="key_id" emptyTitle="No keys initialized" />
      </div>

      {/* Live Mentor Cryptography Demonstrations */}
      <div className="card p-6">
        <h2 className="flex items-center gap-2 text-lg font-bold text-navy-900">
          <Play className="h-5 w-5 text-campusgreen-600" /> Live Cryptography Demonstrations
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Execute real custom cryptographic routines directly on the Flask backend for course evaluation.
        </p>

        <div className="mt-4 flex flex-wrap gap-2.5">
          <button disabled={demoBusy} onClick={() => runDemo('/security/demo/rsa-oaep', 'RSA-OAEP-2048 Encrypt/Decrypt', { message: 'CampusCall-DEK-Demo' })} className="btn-primary text-xs">
            RSA-OAEP-2048 Demo
          </button>
          <button disabled={demoBusy} onClick={() => runDemo('/security/demo/ecc-suite', 'ECC NIST P-256 (ElGamal + ECDH + ECDSA)', { message: 'BRACU ECC ElGamal/ECDH/ECDSA Test' })} className="btn-accent text-xs">
            ECC ElGamal + ECDH + ECDSA Demo
          </button>
          <button disabled={demoBusy} onClick={() => runDemo('/security/demo/hmac-tamper', 'HMAC-SHA256 Tampering Detection')} className="btn-danger text-xs">
            HMAC Tamper Test
          </button>
          <button disabled={demoBusy} onClick={() => runDemo('/security/demo/pbkdf2', 'Custom PBKDF2-HMAC-SHA256')} className="btn-secondary text-xs">
            PBKDF2 Salt Demo
          </button>
          <button disabled={demoBusy} onClick={() => runDemo('/security/demo/session-signature', 'ECDSA-P256 Session Signature')} className="btn-green text-xs">
            Session Signature Demo
          </button>
        </div>

        {demoResult && (
          <div className="mt-4 rounded-xl bg-navy-950 p-4 text-xs text-skyaccent-200">
            <p className="mb-2 font-bold text-white">{demoTitle}</p>
            <pre className="overflow-x-auto whitespace-pre-wrap font-mono leading-relaxed">
              {JSON.stringify(demoResult, null, 2)}
            </pre>
          </div>
        )}
      </div>

      {/* Key Rotation History */}
      <div className="card p-5">
        <h2 className="mb-3 text-base font-bold text-navy-900">Key Rotation History</h2>
        {(overview?.rotation_history || []).length === 0 ? (
          <p className="py-4 text-sm text-slate-400">No key rotations performed yet. Click “Rotate” on any active key above to test live rotation.</p>
        ) : (
          <div className="divide-y divide-slate-100 text-sm">
            {overview.rotation_history.map((r) => (
              <div key={r.id} className="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center">
                <div>
                  <Badge tone="navy">{labelize(r.purpose)}</Badge>{' '}
                  <span className="font-mono text-xs text-slate-600">{r.old_key_id} → {r.new_key_id}</span>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Re-encrypted {r.records_reencrypted} · Verified {r.records_verified} · {r.notes}
                  </p>
                </div>
                <span className="text-xs text-slate-400">{formatDateTime(r.completed_at)}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Direct PostgreSQL Ciphertext Inspector */}
      <div className="card p-5">
        <h2 className="mb-1 flex items-center gap-2 text-base font-bold text-navy-900">
          <Database className="h-4 w-4 text-navy-700" /> Raw PostgreSQL Ciphertext Inspection
        </h2>
        <p className="mb-4 text-xs text-slate-500">
          Proves sensitive fields are NOT stored in plaintext inside PostgreSQL (`users` shows scrubbed placeholders; real values exist only as pure RSA-OAEP-2048 or ECC ElGamal P-256 ciphertexts).
        </p>

        <div className="mb-5 overflow-x-auto rounded-xl border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 font-bold uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">User ID</th>
                <th className="px-3 py-2">Raw full_name</th>
                <th className="px-3 py-2">Raw username</th>
                <th className="px-3 py-2">Raw email</th>
                <th className="px-3 py-2">Encrypted Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono">
              {(ciphertext?.users_table_raw || []).map((u) => (
                <tr key={u.id}>
                  <td className="px-3 py-2">{u.id}</td>
                  <td className="px-3 py-2 text-rose-700">{u.full_name}</td>
                  <td className="px-3 py-2 text-rose-700">{u.username}</td>
                  <td className="px-3 py-2 text-rose-700">{u.email}</td>
                  <td className="px-3 py-2">{String(u.is_encrypted)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 font-bold uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">Entity / Field</th>
                <th className="px-3 py-2">Algorithm</th>
                <th className="px-3 py-2">Key Ver</th>
                <th className="px-3 py-2">Ciphertext (b64 prefix)</th>
                <th className="px-3 py-2">HMAC-SHA256 (prefix)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono">
              {(ciphertext?.encrypted_envelopes || []).slice(0, 10).map((e, i) => (
                <tr key={i}>
                  <td className="px-3 py-2 text-navy-900">{e.entity_type}:{e.entity_id}.{e.field_name}</td>
                  <td className="px-3 py-2 text-skyaccent-700">{e.wrap_algorithm}</td>
                  <td className="px-3 py-2">v{e.key_version}</td>
                  <td className="px-3 py-2 text-slate-500">{e.ciphertext_preview}...</td>
                  <td className="px-3 py-2 text-campusgreen-700">{e.hmac_sha256.slice(0, 20)}...</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Security Audit Logs */}
      <div>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-lg font-bold text-navy-900">
            <Activity className="h-5 w-5 text-skyaccent-600" /> Security Audit Logs
          </h2>
          <select
            className="input-field w-44 text-xs"
            value={auditOutcome}
            onChange={(e) => {
              setAuditOutcome(e.target.value);
              setAuditPage(1);
            }}
          >
            <option value="">All Outcomes</option>
            <option value="success">Success</option>
            <option value="failure">Failure</option>
            <option value="blocked">Blocked</option>
          </select>
        </div>
        <DataTable columns={auditColumns} rows={auditLogs} emptyTitle="No security events yet" />
        <Pagination pagination={auditPagination} onPageChange={setAuditPage} />
      </div>

      <ConfirmDialog
        open={Boolean(rotateTarget)}
        onClose={() => setRotateTarget(null)}
        onConfirm={handleRotate}
        loading={rotating}
        title={`Rotate ${rotateTarget ? labelize(rotateTarget) : ''} Key?`}
        confirmLabel="Rotate & Re-encrypt"
        message="A new key version will be generated, all records bound to the current key will be re-encrypted and verified before the old key is retired."
      />
    </div>
  );
}
