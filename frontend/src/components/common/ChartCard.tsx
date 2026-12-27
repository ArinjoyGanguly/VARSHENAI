import type { ReactNode } from 'react';

interface ChartCardProps {
  title: string;
  description?: string;
  headerRight?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function ChartCard({
  title,
  description,
  headerRight,
  children,
  className = '',
}: ChartCardProps) {
  return (
    <section className={`glass-surface rounded-xl p-5 sm:p-6 flex flex-col ${className}`}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-white/[0.07]">
        <div>
          <h3 className="font-[var(--font-display)] text-base font-semibold text-[#F4F8FC]">
            {title}
          </h3>
          {description && (
            <p className="mt-1 text-xs text-[#91A5BA]">{description}</p>
          )}
        </div>
        {headerRight && <div className="shrink-0">{headerRight}</div>}
      </div>
      <div className="pt-5 flex-1 min-h-[240px] flex flex-col">{children}</div>
    </section>
  );
}
