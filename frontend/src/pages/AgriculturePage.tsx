import { Sprout } from 'lucide-react';
import { ChartCard } from '@/components/common/ChartCard';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import { MetricCard } from '@/components/common/MetricCard';
import { useAgricultureInsights, useBackendHealth } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

const STRESS_BADGE: Record<string, string> = {
  low: 'border-[#20D6A0]/30 bg-[#20D6A0]/10 text-[#20D6A0]',
  moderate: 'border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#F59E0B]',
  high: 'border-[#F43F5E]/30 bg-[#F43F5E]/10 text-[#F43F5E]',
  unknown: 'border-white/15 bg-white/5 text-[#91A5BA]',
};

export function AgriculturePage() {
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const agri = useAgricultureInsights(dateRange, undefined, isConnected);

  const records = isConnected ? agri.data : undefined;
  const highStressCount = records
    ? records.filter((r) => r.moistureStressLevel === 'high').length
    : null;
  const lowStressCount = records
    ? records.filter((r) => r.moistureStressLevel === 'low').length
    : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#20D6A0]">
            Agro-Climatic Risk
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            Agricultural Rainfall Insights
          </h1>
        </div>
        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Evaluated Districts"
          value={records ? records.length : null}
          statusLabel={isConnected ? 'IMD Derived' : 'Offline'}
          accent="emerald"
          icon={<Sprout className="h-4 w-4" />}
        />
        <MetricCard
          title="Favorable Moisture"
          value={lowStressCount}
          subtitle="Low precipitation stress index"
          accent="blue"
        />
        <MetricCard
          title="High Stress Districts"
          value={highStressCount}
          statusLabel={isConnected ? 'Flagged' : 'Offline'}
          accent="amber"
        />
      </div>

      <ChartCard
        title="District Sowing Window & Moisture Stress"
        description="Crop-season precipitation sufficiency evaluated against IMD historical departure normals"
      >
        {!isConnected ? (
          <EmptyState
            icon={<Sprout className="h-5 w-5" />}
            title="Agricultural Insights Offline"
            description="Start the FastAPI backend to load district-level moisture stress and sowing advisories."
          />
        ) : agri.isLoading ? (
          <LoadingSkeleton lines={4} heightClass="h-10" />
        ) : agri.isError ? (
          <ErrorState message={agri.error.message} onRetry={() => void agri.refetch()} />
        ) : records && records.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {records.map((r) => (
              <div
                key={`${r.districtId}-${r.season}`}
                className="rounded-xl border border-white/10 bg-white/[0.02] p-4 space-y-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-semibold text-sm text-[#F4F8FC]">
                    {r.districtName} · {r.season}
                  </h4>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] capitalize ${
                      STRESS_BADGE[r.moistureStressLevel] ?? STRESS_BADGE.unknown
                    }`}
                  >
                    {r.moistureStressLevel} stress
                  </span>
                </div>
                <p className="text-xs text-[#91A5BA] leading-relaxed">{r.advisory}</p>
                <div className="flex items-center justify-between text-[11px] font-mono pt-1 border-t border-white/[0.06]">
                  <span className="text-[#32D9F0]">Sowing: {r.sowingWindowStatus}</span>
                  {r.soilMoistureIndex !== null && (
                    <span className="text-[#91A5BA]">Index: {r.soilMoistureIndex}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No Agricultural Records Found"
            description="No agro-climatic advisories matched the selected date window."
          />
        )}
      </ChartCard>
    </div>
  );
}
