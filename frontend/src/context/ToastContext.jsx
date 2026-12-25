import { createContext, useCallback, useContext, useState } from 'react';
import { CheckCircle2, XCircle, AlertTriangle, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

let toastId = 1;

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const remove = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const push = useCallback(
    (type, message, title) => {
      const id = toastId++;
      setToasts((prev) => [...prev, { id, type, message, title }]);
      setTimeout(() => remove(id), 4500);
    },
    [remove]
  );

  const value = {
    success: (msg, title = 'Success') => push('success', msg, title),
    error: (msg, title = 'Error') => push('error', msg, title),
    warning: (msg, title = 'Notice') => push('warning', msg, title),
    info: (msg, title = 'Info') => push('info', msg, title),
  };

  const styles = {
    success: { icon: CheckCircle2, border: 'border-campusgreen-200', bg: 'bg-white', iconColor: 'text-campusgreen-600' },
    error: { icon: XCircle, border: 'border-rose-200', bg: 'bg-white', iconColor: 'text-rose-600' },
    warning: { icon: AlertTriangle, border: 'border-amber-200', bg: 'bg-white', iconColor: 'text-amber-600' },
    info: { icon: Info, border: 'border-skyaccent-200', bg: 'bg-white', iconColor: 'text-skyaccent-600' },
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="fixed bottom-4 right-4 z-[100] flex max-w-sm flex-col gap-2.5 pointer-events-none">
        {toasts.map((t) => {
          const st = styles[t.type] || styles.info;
          const Icon = st.icon;
          return (
            <div
              key={t.id}
              className={`pointer-events-auto animate-slide-in flex items-start gap-3 rounded-xl border ${st.border} ${st.bg} p-3.5 shadow-lg`}
            >
              <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${st.iconColor}`} />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-bold uppercase tracking-wide text-slate-800">{t.title}</p>
                <p className="mt-0.5 text-sm text-slate-600">{t.message}</p>
              </div>
              <button
                onClick={() => remove(t.id)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="Dismiss notification"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
