import { useState } from 'react';
import { BarChart3, Filter } from 'lucide-react';
import { RainfallTimeSeriesChart } from '@/components/charts/RainfallTimeSeriesChart';
import { ChartCard } from '@/components/common/ChartCard';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { MetricCard } from '@/components/common/MetricCard';
import {
  useBackendHealth,
  useRainfallAnalytics,
  useRainfallComparison,
  useStatesQuery,
} from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

export function AnalyticsPage() {
  const [stateFilter, setStateFilter] = useState<string>('');
  const [aggregation, setAggregation] = useState<'daily' | 'monthly' | 'annual'>('daily');
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange, preferences } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const statesQuery = useStatesQuery(isConnected);
  const analytics = useRainfallAnalytics(
    dateRange,
    stateFilter || undefined,
    aggregation,
    isConnected
  );
  const comparison = useRainfallComparison(dateRange, stateFilter || undefined, isConnected);

  const data = isConnected ? analytics.data : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#437CFF]">
            Historical Rainfall Analytics
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            Precipitation &amp; Source Comparison
          </h1>
        </div>
        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      <div className="glass-surface rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3 text-xs text-[#91A5BA]">
          <Filter className="h-4 w-4 text-[#32D9F0]" />
          <select
            value={stateFilter}
            onChange={(e) => setStateFilter(e.target.value)}
            aria-label="Filter by state"
            className="rounded-lg border border-white/10 bg-[#050914] px-3 py-1.5 text-xs text-[#F4F8FC] focus:border-[#32D9F0]/50 focus:outline-none"
          >
            <option value="">All States &amp; UTs (India)</option>
            {statesQuery.data?.map((st) => (
              <option key={st.code} value={st.name}>
                {st.name} ({st.district_count})
              </option>
            ))}
          </select>

          <div className="inline-flex rounded-lg border border-white/10 bg-[#050914] p-0.5">
            {(['daily', 'monthly', 'annual'] as const).map((agg) => (
              <button
                key={agg}
                type="button"
                onClick={() => setAggregation(agg)}
                className={`rounded-md px-2.5 py-1 capitalize transition-colors cursor-pointer ${
                  aggregation === agg
                    ? 'bg-[#32D9F0]/15 text-[#32D9F0]'
                    : 'text-[#91A5BA] hover:text-[#F4F8FC]'
                }`}
              >
                {agg}
              </button>
            ))}
          </div>
        </div>
        <span className="font-mono text-[11px] text-[#91A5BA]">
          Units: {preferences.unit.toUpperCase()}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Mean Period Total"
          value={data?.periodTotalMm ?? null}
          unit={preferences.unit}
          accent="cyan"
          icon={<BarChart3 className="h-4 w-4" />}
          isLoading={isConnected && analytics.isLoading}
        />
        <MetricCard
          title="Climatology Normal"
          value={data?.climatologyNormalMm ?? null}
          unit={preferences.unit}
          accent="emerald"
        />
        <MetricCard
          title="Departure"
          value={
            data?.departurePct !== null && data?.departurePct !== undefined
              ? `${data.departurePct > 0 ? '+' : ''}${data.departurePct}%`
              : null
          }
          accent="blue"
        />
      </div>

      <ChartCard
        title="Observed Precipitation vs Long-Period Normal"
        description={`${stateFilter || 'All India'} · ${aggregation} aggregation`}
      >
        <RainfallTimeSeriesChart
          data={data?.series}
          isLoading={analytics.isLoading}
          isError={analytics.isError}
          errorMessage={analytics.error?.message}
          onRetry={() => void analytics.refetch()}
          backendStatus={connectionState}
          endpoint="/analytics/rainfall"
          unit={preferences.unit}
        />
      </ChartCard>

      {isConnected && comparison.data && comparison.data.length > 0 && (
        <ChartCard
          title="Multi-Source Cross-Validation (IMD vs CHIRPS v3.0)"
          description="Independent dataset comparison within selected date window"
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {comparison.data.map((src) => (
              <div
                key={src.source_key}
                className="rounded-xl border border-white/10 bg-[#050914]/65 p-4 space-y-2"
              >
                <div className="text-xs font-semibold text-[#F4F8FC]">{src.source_name}</div>
                <div className="font-mono text-xs text-[#32D9F0]">
                  {src.observation_count.toLocaleString()} records
                </div>
                <div className="text-xs text-[#91A5BA]">
                  Mean per record: <span className="text-[#F4F8FC]">{src.mean_daily_mm ?? '—'} mm</span>
                </div>
              </div>
            ))}
          </div>
        </ChartCard>
      )}
    </div>
  );
}
