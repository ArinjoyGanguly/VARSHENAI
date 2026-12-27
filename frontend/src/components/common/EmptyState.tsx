import type { ReactNode } from 'react';
import { CloudOff } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description: string;
  endpoint?: string;
  icon?: ReactNode;
  action?: ReactNode;
}

export function EmptyState({ title, description, endpoint, icon, action }: EmptyStateProps) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-[#050914]/45 px-6 py-10 text-center">
      <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#32D9F0]/25 bg-[#32D9F0]/10 text-[#32D9F0]">
        {icon ?? <CloudOff className="h-5 w-5" />}
      </div>
      <h4 className="mt-4 font-[var(--font-display)] text-sm sm:text-base font-semibold text-[#F4F8FC]">
        {title}
      </h4>
      <p className="mt-1.5 max-w-md text-xs sm:text-sm text-[#91A5BA] leading-relaxed">
        {description}
      </p>
      {endpoint && (
        <div className="mt-3 rounded-md border border-white/10 bg-white/[0.03] px-3 py-1 font-mono text-[11px] text-[#32D9F0]">
          Endpoint prepared: {endpoint}
        </div>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
