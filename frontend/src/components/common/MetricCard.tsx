import type { ReactNode } from 'react';

interface MetricCardProps {
  title: string;
  value: string | number | null;
  unit?: string;
  subtitle?: string;
  icon?: ReactNode;
  accent?: 'cyan' | 'emerald' | 'blue' | 'amber';
  statusLabel?: string;
  isLoading?: boolean;
}

const ACCENT_MAP = {
  cyan: 'text-[#32D9F0] border-[#32D9F0]/20 bg-[#32D9F0]/10',
  emerald: 'text-[#20D6A0] border-[#20D6A0]/20 bg-[#20D6A0]/10',
  blue: 'text-[#437CFF] border-[#437CFF]/20 bg-[#437CFF]/10',
  amber: 'text-amber-300 border-amber-400/20 bg-amber-400/10',
};

export function MetricCard({
  title,
  value,
  unit,
  subtitle,
  icon,
  accent = 'cyan',
  statusLabel,
  isLoading = false,
}: MetricCardProps) {
  return (
    <div className="glass-surface glass-surface-hover rounded-xl p-5 flex flex-col justify-between gap-4">
      <div className="flex items-start justify-between gap-3">
        <span className="text-xs font-medium uppercase tracking-[0.12em] text-[#91A5BA]">
          {title}
        </span>
        {icon && (
          <div className={`flex h-8 w-8 items-center justify-center rounded-lg border ${ACCENT_MAP[accent]}`}>
            {icon}
          </div>
        )}
      </div>

      {isLoading ? (
        <div className="space-y-2">
          <div className="h-8 w-28 animate-pulse rounded bg-white/10" />
          <div className="h-3.5 w-36 animate-pulse rounded bg-white/5" />
        </div>
      ) : (
        <div>
          <div className="flex items-baseline gap-1.5">
            <span className="font-[var(--font-display)] text-2xl sm:text-3xl font-semibold tracking-tight text-[#F4F8FC]">
              {value !== null && value !== undefined ? value : '—'}
            </span>
            {unit && value !== null && (
              <span className="text-xs font-medium text-[#91A5BA]">{unit}</span>
            )}
          </div>
          {subtitle && (
            <p className="mt-1.5 text-xs text-[#91A5BA] leading-relaxed">{subtitle}</p>
          )}
          {statusLabel && (
            <span className="mt-2 inline-flex items-center rounded-md border border-white/10 bg-white/[0.03] px-2 py-0.5 text-[11px] font-mono text-[#91A5BA]">
              {statusLabel}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
