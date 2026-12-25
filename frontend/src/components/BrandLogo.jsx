import { Compass } from 'lucide-react';

export default function BrandLogo({ dark = false, compact = false }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div
        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl shadow-sm ${
          dark
            ? 'bg-skyaccent-500/20 text-skyaccent-400 ring-1 ring-inset ring-skyaccent-400/30'
            : 'bg-navy-900 text-skyaccent-400'
        }`}
      >
        <Compass className="h-5 w-5" />
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className={`font-display text-base font-extrabold tracking-tight ${dark ? 'text-white' : 'text-navy-900'}`}>
            Campus<span className={dark ? 'text-skyaccent-400' : 'text-skyaccent-600'}>Call</span>
          </div>
          <div className={`text-[10px] font-semibold uppercase tracking-wider ${dark ? 'text-slate-400' : 'text-slate-500'}`}>
            BRAC University
          </div>
        </div>
      )}
    </div>
  );
}
