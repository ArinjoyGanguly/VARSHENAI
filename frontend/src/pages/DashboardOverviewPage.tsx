import { Link } from 'react-router-dom';
import { AlertOctagon, ArrowUpRight, CalendarRange, Globe2, MapPin } from 'lucide-react';
import { RainfallTimeSeriesChart } from '@/components/charts/RainfallTimeSeriesChart';
import { ChartCard } from '@/components/common/ChartCard';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { EmptyState } from '@/components/common/EmptyState';
import { MetricCard } from '@/components/common/MetricCard';
import { useBackendHealth, useDashboardOverview } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

export function DashboardOverviewPage() {
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange, preferences } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const overview = useDashboardOverview(dateRange, isConnected);
  const data = isConnected ? overview.data : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#32D9F0]">
            Climate Intelligence Overview
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            India Rainfall Command Center
          </h1>
        </div>
        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Monitored Districts"
          value={data?.activeDistrictsCount ?? null}
          subtitle={data ? `Across ${data.monitoredStatesCount} states & UTs` : 'Loading district coverage'}
          accent="cyan"
          icon={<MapPin className="h-4 w-4" />}
          isLoading={isConnected && overview.isLoading}
        />
        <MetricCard
          title="Flagged Anomalies"
          value={data?.activeAnomaliesCount ?? null}
          subtitle="Significant rainfall departures"
          accent="amber"
          icon={<AlertOctagon className="h-4 w-4" />}
          isLoading={isConnected && overview.isLoading}
        />
        <MetricCard
          title="Latest Observation"
          value={data?.latestObservationDate ?? null}
          subtitle="Most recent verified record"
          accent="emerald"
          icon={<CalendarRange className="h-4 w-4" />}
          isLoading={isConnected && overview.isLoading}
        />
        <MetricCard
          title="Monitored States"
          value={data?.monitoredStatesCount ?? null}
          subtitle="States & Union Territories"
          accent="blue"
          icon={<Globe2 className="h-4 w-4" />}
          isLoading={isConnected && overview.isLoading}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-8">
          <ChartCard
            title="Regional Rainfall vs Climatological Normal"
            description={`Window: ${dateRange.startDate} to ${dateRange.endDate}`}
            headerRight={
              <Link
                to="/dashboard/analytics"
                className="inline-flex items-center gap-1 text-xs font-medium text-[#32D9F0] hover:underline"
              >
                Analytics
                <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            }
          >
            <RainfallTimeSeriesChart
              data={data?.regionalSummary}
              isLoading={overview.isLoading}
              isError={overview.isError}
              errorMessage={overview.error?.message}
              onRetry={() => void overview.refetch()}
              backendStatus={connectionState}
              endpoint="/dashboard/overview"
              unit={preferences.unit}
            />
          </ChartCard>
        </div>

        <div className="xl:col-span-4">
          <ChartCard
            title="Top Rainfall Anomalies"
            description="Strongest statistical departures"
            headerRight={
              <Link
                to="/dashboard/anomalies"
                className="inline-flex items-center gap-1 text-xs font-medium text-[#32D9F0] hover:underline"
              >
                View All
                <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            }
          >
            {isConnected && data?.topAnomalies && data.topAnomalies.length > 0 ? (
              <ul className="space-y-2.5 max-h-[290px] overflow-y-auto pr-1">
                {data.topAnomalies.map((ev) => (
                  <li
                    key={ev.id}
                    className="rounded-xl border border-white/10 bg-white/[0.02] p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Link
                        to={`/district/${encodeURIComponent(ev.districtId)}`}
                        className="font-semibold text-[#F4F8FC] hover:text-[#32D9F0] truncate"
                      >
                        {ev.districtName}, {ev.state}
                      </Link>
                      <span className="font-mono text-amber-300 shrink-0">{ev.date}</span>
                    </div>
                    <p className="mt-1 text-[#91A5BA] line-clamp-2">{ev.summary}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                title="No Anomaly Records"
                description="Anomaly alerts will appear when rainfall departures are detected."
              />
            )}
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
