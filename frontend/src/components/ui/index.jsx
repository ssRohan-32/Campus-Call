import { useEffect } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Loader2,
  X,
  Inbox,
  UploadCloud,
  FileText,
} from 'lucide-react';
import { TASK_STATUS_META } from '../../utils/constants';
import { getInitials } from '../../utils/format';

export function LoadingSpinner({ label = 'Loading...', fullPage = false }) {
  const inner = (
    <div className="flex flex-col items-center justify-center gap-3 py-12 text-slate-500">
      <Loader2 className="h-7 w-7 animate-spin text-skyaccent-600" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
  if (fullPage) {
    return <div className="flex min-h-[60vh] items-center justify-center">{inner}</div>;
  }
  return inner;
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }) {
  return (
    <div className="card flex flex-col items-center justify-center px-6 py-14 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-navy-50 text-navy-700">
        <Icon className="h-7 w-7" />
      </div>
      <h3 className="text-base font-bold text-navy-900">{title}</h3>
      {description && <p className="mt-1.5 max-w-md text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions, eyebrow }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && (
          <p className="mb-1 text-xs font-bold uppercase tracking-wider text-skyaccent-600">{eyebrow}</p>
        )}
        <h1 className="text-2xl font-extrabold tracking-tight text-navy-900 sm:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function TaskStatusBadge({ status }) {
  const meta = TASK_STATUS_META[status] || {
    label: status,
    bg: 'bg-slate-100',
    text: 'text-slate-700',
    ring: 'ring-slate-200',
    dot: 'bg-slate-400',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${meta.bg} ${meta.text} ${meta.ring}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
      {meta.label}
    </span>
  );
}

export function Badge({ children, tone = 'slate', className = '' }) {
  const map = {
    navy: 'bg-navy-50 text-navy-800 ring-navy-200',
    sky: 'bg-skyaccent-50 text-skyaccent-700 ring-skyaccent-200',
    green: 'bg-campusgreen-50 text-campusgreen-700 ring-campusgreen-200',
    amber: 'bg-amber-50 text-amber-700 ring-amber-200',
    rose: 'bg-rose-50 text-rose-700 ring-rose-200',
    purple: 'bg-purple-50 text-purple-700 ring-purple-200',
    slate: 'bg-slate-100 text-slate-700 ring-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${map[tone] || map.slate} ${className}`}
    >
      {children}
    </span>
  );
}

export function StatCard({ label, value, icon: Icon, trend, tone = 'navy', subtitle }) {
  const iconBg = {
    navy: 'bg-navy-900 text-white',
    sky: 'bg-skyaccent-100 text-skyaccent-700',
    green: 'bg-campusgreen-100 text-campusgreen-700',
    amber: 'bg-amber-100 text-amber-700',
    rose: 'bg-rose-100 text-rose-700',
    purple: 'bg-purple-100 text-purple-700',
  };
  return (
    <div className="card flex items-start justify-between gap-4 p-5">
      <div className="min-w-0">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
        <p className="mt-2 font-display text-2xl font-extrabold tracking-tight text-navy-900 sm:text-3xl">
          {value}
        </p>
        {(subtitle || trend) && (
          <p className="mt-1 text-xs text-slate-500">
            {trend && <span className="font-semibold text-campusgreen-600">{trend} </span>}
            {subtitle}
          </p>
        )}
      </div>
      {Icon && (
        <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${iconBg[tone] || iconBg.navy}`}>
          <Icon className="h-5 w-5" />
        </div>
      )}
    </div>
  );
}

export function Avatar({ name, size = 'md', className = '' }) {
  const sizes = {
    sm: 'h-8 w-8 text-xs',
    md: 'h-10 w-10 text-sm',
    lg: 'h-14 w-14 text-lg',
  };
  return (
    <div
      className={`flex shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-navy-800 to-skyaccent-600 font-bold text-white ${sizes[size]} ${className}`}
    >
      {getInitials(name)}
    </div>
  );
}

export function Modal({ open, onClose, title, subtitle, children, size = 'md' }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  const maxW = {
    sm: 'max-w-md',
    md: 'max-w-lg',
    lg: 'max-w-2xl',
    xl: 'max-w-4xl',
  }[size] || 'max-w-lg';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-navy-950/50 backdrop-blur-xs transition-opacity"
        onClick={onClose}
      />
      <div className={`relative z-10 w-full ${maxW} max-h-[90vh] overflow-y-auto animate-fade-in rounded-2xl border border-slate-200 bg-white shadow-2xl`}>
        <div className="sticky top-0 z-10 flex items-start justify-between border-b border-slate-100 bg-white/95 px-6 py-4 backdrop-blur">
          <div>
            <h2 className="text-lg font-bold text-navy-900">{title}</h2>
            {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-6 py-5">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({
  open,
  onClose,
  onConfirm,
  title = 'Confirm Action',
  message,
  confirmLabel = 'Confirm',
  tone = 'primary',
  loading = false,
}) {
  const btnClass = tone === 'danger' ? 'btn-danger' : tone === 'green' ? 'btn-green' : 'btn-primary';
  return (
    <Modal open={open} onClose={onClose} title={title} size="sm">
      <p className="text-sm leading-relaxed text-slate-600">{message}</p>
      <div className="mt-6 flex justify-end gap-2.5">
        <button type="button" onClick={onClose} className="btn-secondary" disabled={loading}>
          Cancel
        </button>
        <button type="button" onClick={onConfirm} className={btnClass} disabled={loading}>
          {loading ? 'Processing...' : confirmLabel}
        </button>
      </div>
    </Modal>
  );
}

export function Pagination({ pagination, onPageChange }) {
  if (!pagination || pagination.total_pages <= 1) return null;
  const { page, total_pages, total } = pagination;
  return (
    <div className="mt-6 flex flex-col items-center justify-between gap-3 border-t border-slate-200/70 pt-4 sm:flex-row">
      <p className="text-xs font-medium text-slate-500">
        Page <span className="font-bold text-navy-900">{page}</span> of{' '}
        <span className="font-bold text-navy-900">{total_pages}</span> · {total} total records
      </p>
      <div className="flex items-center gap-2">
        <button
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          className="btn-secondary px-3 py-1.5 text-xs"
        >
          <ChevronLeft className="h-4 w-4" /> Previous
        </button>
        <button
          onClick={() => onPageChange(page + 1)}
          disabled={page >= total_pages}
          className="btn-secondary px-3 py-1.5 text-xs"
        >
          Next <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

export function DataTable({ columns, rows, keyField = 'id', emptyTitle = 'No records found', emptyDescription }) {
  if (!rows || rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }
  return (
    <div className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200/80 text-left text-sm">
          <thead className="bg-slate-50/90">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={`whitespace-nowrap px-4 py-3 text-xs font-bold uppercase tracking-wider text-slate-500 ${col.className || ''}`}
                >
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {rows.map((row) => (
              <tr key={row[keyField]} className="transition-colors hover:bg-slate-50/70">
                {columns.map((col) => (
                  <td key={col.key} className={`px-4 py-3.5 align-middle text-slate-700 ${col.cellClass || ''}`}>
                    {col.render ? col.render(row) : row[col.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function FileDropzone({ file, onFileChange, accept, label = 'Upload Attachment', helper = 'PNG, JPG, PDF, DOC, DOCX, TXT, or ZIP (max 5 MB)' }) {
  return (
    <div>
      <label className="label-text">{label}</label>
      <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50/60 px-4 py-5 text-center transition hover:border-skyaccent-400 hover:bg-skyaccent-50/40">
        {file ? (
          <div className="flex items-center gap-2 text-sm font-semibold text-navy-800">
            <FileText className="h-5 w-5 text-skyaccent-600" />
            <span>{file.name}</span>
            <span className="text-xs font-normal text-slate-500">
              ({(file.size / 1024).toFixed(1)} KB)
            </span>
          </div>
        ) : (
          <>
            <UploadCloud className="mb-2 h-7 w-7 text-slate-400" />
            <p className="text-sm font-medium text-slate-700">Click to choose a file</p>
            <p className="mt-0.5 text-xs text-slate-400">{helper}</p>
          </>
        )}
        <input
          type="file"
          className="hidden"
          accept={accept}
          onChange={(e) => onFileChange(e.target.files?.[0] || null)}
        />
      </label>
      {file && (
        <button
          type="button"
          onClick={() => onFileChange(null)}
          className="mt-1.5 text-xs font-semibold text-rose-600 hover:underline"
        >
          Remove selected file
        </button>
      )}
    </div>
  );
}
