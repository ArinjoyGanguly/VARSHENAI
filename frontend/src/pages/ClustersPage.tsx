import { Layers, Sparkles } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts';
import { ChartCard } from '@/components/common/ChartCard';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import { MetricCard } from '@/components/common/MetricCard';
import { useBackendHealth, useClusters, useModelvarshaDetails } from '@/hooks/useClimateQueries';

export function ClustersPage() {
  const { connectionState } = useBackendHealth();
  const isConnected = connectionState === 'connected';
  const clusters = useClusters(isConnected);
  const modelvarsha = useModelvarshaDetails(isConnected);

  const items = isConnected ? clusters.data : undefined;
  const kmeansMetrics = modelvarsha.data?.kmeans_metrics as
    | { silhouette_score?: number; inertia?: number; n_districts?: number }
    | undefined;
  const pcaVariance = (modelvarsha.data?.pca.explained_variance ?? []).slice(0, 20).map((row) => ({
    component: row.component,
    individualPct: Number((row.explained_variance_ratio * 100).toFixed(2)),
    cumulativePct: Number((row.cumulative_variance_ratio * 100).toFixed(2)),
  }));
  const pcaProjections = (modelvarsha.data?.pca.temporal_projections ?? []).slice(-180);

  return (
    <div className="space-y-6">
      <div>
        <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#32D9F0]">
          Unsupervised Climate Regimes · modelvarsha
        </span>
        <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
          District Clustering &amp; PCA Modes
        </h1>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Identified Regimes"
          value={items ? items.length : null}
          statusLabel={isConnected ? 'K-Means (k=3)' : 'Offline'}
          accent="cyan"
          icon={<Layers className="h-4 w-4" />}
        />
        <MetricCard
          title="Silhouette Score"
          value={
            kmeansMetrics?.silhouette_score !== undefined
              ? kmeansMetrics.silhouette_score.toFixed(3)
              : null
          }
          subtitle="Cluster separation metric"
          accent="blue"
        />
        <MetricCard
          title="Clustered Districts"
          value={
            kmeansMetrics?.n_districts ??
            (items ? items.reduce((acc, c) => acc + c.districtCount, 0) : null)
          }
          statusLabel={isConnected ? 'All-India Profiled' : 'Offline'}
          accent="emerald"
        />
        <MetricCard
          title="PCA Retained Variance"
          value={
            pcaVariance.length > 0
              ? `${pcaVariance[pcaVariance.length - 1].cumulativePct}%`
              : null
          }
          subtitle="Top 20 spatial modes (100 total = 77.9%)"
          accent="amber"
          icon={<Sparkles className="h-4 w-4" />}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7">
          <ChartCard
            title="Rainfall Regime Clusters"
            description="Districts grouped by mean daily rainfall, seasonality variability, and dry-spell duration"
          >
            {!isConnected ? (
              <EmptyState
                icon={<Layers className="h-5 w-5" />}
                title="Cluster Profiles Offline"
                description="Start the FastAPI backend to load K-Means cluster centroids and district assignments."
              />
            ) : clusters.isLoading ? (
              <LoadingSkeleton lines={4} heightClass="h-12" />
            ) : clusters.isError ? (
              <ErrorState message={clusters.error.message} onRetry={() => void clusters.refetch()} />
            ) : items && items.length > 0 ? (
              <div className="grid grid-cols-1 gap-4">
                {items.map((c) => (
                  <div
                    key={c.clusterId}
                    className="rounded-xl border border-white/10 bg-white/[0.02] p-4 space-y-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="font-[var(--font-display)] text-base font-semibold text-[#F4F8FC]">
                        Cluster {c.clusterId}: {c.label}
                      </h4>
                      <span className="rounded-full border border-[#32D9F0]/25 bg-[#32D9F0]/10 px-2.5 py-0.5 font-mono text-xs text-[#32D9F0]">
                        {c.districtCount} districts
                      </span>
                    </div>
                    <p className="text-xs text-[#91A5BA] leading-relaxed">{c.description}</p>
                    <div className="grid grid-cols-2 gap-2 pt-1 text-xs font-mono">
                      <div className="rounded-lg bg-[#050914] p-2.5">
                        <span className="text-[#91A5BA] block text-[10px]">
                          Estimated Annual Equivalent
                        </span>
                        <span className="text-[#F4F8FC]">{c.meanAnnualRainfallMm ?? '—'} mm</span>
                      </div>
                      <div className="rounded-lg bg-[#050914] p-2.5">
                        <span className="text-[#91A5BA] block text-[10px]">
                          Wet-Day Share / Frequency
                        </span>
                        <span className="text-[#20D6A0]">
                          {c.monsoonSharePct !== null ? `${c.monsoonSharePct}%` : '—'}
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                title="No Cluster Definitions Returned"
                description="No cluster summaries available."
              />
            )}
          </ChartCard>
        </div>

        <div className="xl:col-span-5">
          <ChartCard
            title="District Count per Cluster"
            description="Distribution of Indian districts across K-Means precipitation regimes"
          >
            {items && items.length > 0 ? (
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={items} margin={{ top: 10, right: 16, left: -12, bottom: 8 }}>
                    <CartesianGrid stroke="rgba(145,165,186,0.08)" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fill: '#91A5BA', fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: '#91A5BA', fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgba(8, 22, 38, 0.96)',
                        border: '1px solid rgba(255,255,255,0.12)',
                        borderRadius: '10px',
                        fontSize: '12px',
                        color: '#F4F8FC',
                      }}
                    />
                    <Bar
                      dataKey="districtCount"
                      name="Districts"
                      fill="#20D6A0"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-80 flex items-center justify-center text-xs text-[#91A5BA]">
                Cluster counts will visualize once connected.
              </div>
            )}
          </ChartCard>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-6">
          <ChartCard
            title="PCA Cumulative Explained Variance (Top 20 Modes)"
            description="Variance captured across 4,964 gridded IMD land coordinates (2021–2025)"
          >
            {pcaVariance.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={pcaVariance}
                    margin={{ top: 10, right: 16, left: -8, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="pcaVarFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#437CFF" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#437CFF" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="rgba(145,165,186,0.08)" vertical={false} />
                    <XAxis
                      dataKey="component"
                      tick={{ fill: '#91A5BA', fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      unit="%"
                      tick={{ fill: '#91A5BA', fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgba(8, 22, 38, 0.96)',
                        border: '1px solid rgba(255,255,255,0.12)',
                        borderRadius: '10px',
                        fontSize: '12px',
                        color: '#F4F8FC',
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="cumulativePct"
                      name="Cumulative Variance (%)"
                      stroke="#437CFF"
                      strokeWidth={2}
                      fill="url(#pcaVarFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-72 flex items-center justify-center text-xs text-[#91A5BA]">
                PCA spectrum loads from backend modelvarsha artifacts.
              </div>
            )}
          </ChartCard>
        </div>

        <div className="xl:col-span-6">
          <ChartCard
            title="PCA Temporal Projection (PC1 vs PC2)"
            description="Recent 180 daily gridded rainfall states projected onto the top two orthogonal modes"
          >
            {pcaProjections.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 10, right: 16, left: -8, bottom: 0 }}>
                    <CartesianGrid stroke="rgba(145,165,186,0.08)" />
                    <XAxis
                      type="number"
                      dataKey="pc1"
                      name="PC1"
                      tick={{ fill: '#91A5BA', fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      type="number"
                      dataKey="pc2"
                      name="PC2"
                      tick={{ fill: '#91A5BA', fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <ZAxis range={[24, 24]} />
                    <Tooltip
                      cursor={{ strokeDasharray: '3 3' }}
                      contentStyle={{
                        backgroundColor: 'rgba(8, 22, 38, 0.96)',
                        border: '1px solid rgba(255,255,255,0.12)',
                        borderRadius: '10px',
                        fontSize: '12px',
                        color: '#F4F8FC',
                      }}
                    />
                    <Scatter
                      name="Daily Grid State"
                      data={pcaProjections}
                      fill="#32D9F0"
                      fillOpacity={0.7}
                    />
                  </ScatterChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-72 flex items-center justify-center text-xs text-[#91A5BA]">
                Temporal projection points load from backend modelvarsha artifacts.
              </div>
            )}
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
