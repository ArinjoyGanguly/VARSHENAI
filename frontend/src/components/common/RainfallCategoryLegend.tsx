import { RAINFALL_CATEGORIES } from '@/utils/constants';

interface RainfallCategoryLegendProps {
  compact?: boolean;
  className?: string;
}

export function RainfallCategoryLegend({ compact = false, className = '' }: RainfallCategoryLegendProps) {
  return (
    <div className={`glass-surface rounded-xl p-4 ${className}`}>
      <div className="flex items-center justify-between gap-2 mb-3">
        <span className="text-xs font-medium uppercase tracking-[0.12em] text-[#91A5BA]">
          IMD Departure Classification
        </span>
        <span className="text-[11px] font-mono text-[#91A5BA]">% from Long Period Avg</span>
      </div>
      <div className={`grid gap-2 ${compact ? 'grid-cols-2 sm:grid-cols-3' : 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-6'}`}>
        {RAINFALL_CATEGORIES.map((cat) => (
          <div
            key={cat.key}
            className="flex items-center gap-2 rounded-lg border border-white/[0.07] bg-white/[0.02] px-2.5 py-2"
          >
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full"
              style={{ backgroundColor: cat.color, boxShadow: `0 0 8px ${cat.color}66` }}
            />
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-[#F4F8FC]">{cat.label}</div>
              <div className="truncate text-[10px] font-mono text-[#91A5BA]">{cat.range}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
