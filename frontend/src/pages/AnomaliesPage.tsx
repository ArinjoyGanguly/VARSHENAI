import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertOctagon, ShieldAlert } from 'lucide-react';
import { ChartCard } from '@/components/common/ChartCard';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import { MetricCard } from '@/components/common/MetricCard';
import { useAnomalies, useBackendHealth, useModelvarshaDetails } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

export function AnomaliesPage() {
  const [severity, setSeverity] = useState<string>('all');
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const anomalies = useAnomalies(
    dateRange,
    severity === 'all' ? undefined : severity,
    isConnected
  );
  const mvQuery = useModelvarshaDetails(isConnected);

  const list = isConnected ? anomalies.data : undefined;
  const ifMetrics = mvQuery.data?.isolation_forest_metrics as
    | {
        overall?: { total_observations?: number; total_anomalies?: number; anomaly_pct?: number };
      }
    | undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-amber-300">
            Climate Anomaly Monitor
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            AI Rainfall Anomaly Detection
          </h1>
        </div>
        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Flagged Events in View"
          value={list ? list.length : null}
          accent="amber"
          icon={<AlertOctagon className="h-4 w-4" />}
        />
        <MetricCard
          title="2021–2025 Grid Observations"
          value={ifMetrics?.overall?.total_observations?.toLocaleString() ?? null}
          subtitle={
            ifMetrics?.overall?.anomaly_pct
              ? `${ifMetrics.overall.anomaly_pct}% anomaly rate`
              : undefined
          }
          accent="cyan"
        />
        <MetricCard
          title="Detection Mode"
          value="Automated AI"
          subtitle="Statistical departures (not flood/drought risk alone)"
          accent="emerald"
          icon={<ShieldAlert className="h-4 w-4" />}
        />
      </div>

      <ChartCard
        title="Detected Anomaly Events"
        description="District & grid-cell statistical rainfall departures"
        headerRight={
          <div className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-[#050914] p-1 text-xs">
            {['all', 'moderate', 'high', 'extreme'].map((tier) => (
              <button
                key={tier}
                type="button"
                onClick={() => setSeverity(tier)}
                className={`rounded-md px-2.5 py-1 capitalize transition-colors cursor-pointer ${
                  severity === tier
                    ? 'bg-[#32D9F0]/15 text-[#32D9F0]'
                    : 'text-[#91A5BA] hover:text-[#F4F8FC]'
                }`}
              >
                {tier}
              </button>
            ))}
          </div>
        }
      >
        {!isConnected ? (
          <EmptyState
            icon={<AlertOctagon className="h-5 w-5" />}
            title="Backend Unavailable"
            description="Start the FastAPI backend to load Isolation Forest anomaly records."
          />
        ) : anomalies.isLoading ? (
          <LoadingSkeleton lines={5} heightClass="h-10" />
        ) : anomalies.isError ? (
          <ErrorState message={anomalies.error.message} onRetry={() => void anomalies.refetch()} />
        ) : list && list.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/10 text-[#91A5BA] uppercase font-mono text-[10px]">
                <tr>
                  <th className="py-2.5 pr-4">Location</th>
                  <th className="py-2.5 pr-4">Date</th>
                  <th className="py-2.5 pr-4">Severity</th>
                  <th className="py-2.5 pr-4">Score</th>
                  <th className="py-2.5">Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {list.map((ev) => (
                  <tr key={ev.id} className="hover:bg-white/[0.02]">
                    <td className="py-3 pr-4 font-medium text-[#F4F8FC]">
                      {ev.districtId.startsWith('grid_') ? (
                        <span>
                          {ev.districtName} · <span className="text-[#91A5BA]">{ev.state}</span>
                        </span>
                      ) : (
                        <Link
                          to={`/district/${encodeURIComponent(ev.districtId)}`}
                          className="hover:text-[#32D9F0]"
                        >
                          {ev.districtName} ({ev.state})
                        </Link>
                      )}
                    </td>
                    <td className="py-3 pr-4 font-mono text-[#91A5BA]">{ev.date}</td>
                    <td className="py-3 pr-4 capitalize text-amber-300">{ev.severity}</td>
                    <td className="py-3 pr-4 font-mono text-[#32D9F0]">{ev.score.toFixed(3)}</td>
                    <td className="py-3 text-[#91A5BA] max-w-md">{ev.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No Anomalies Recorded"
            description="No anomaly records matched the selected date window and severity filter."
          />
        )}
      </ChartCard>
    </div>
  );
}
