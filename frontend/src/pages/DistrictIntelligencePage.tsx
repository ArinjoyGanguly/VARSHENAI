import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Droplets,
  Flame,
  Layers,
  MapPin,
  RefreshCw,
  Sparkles,
  Sprout,
  Waves,
} from 'lucide-react';
import { RainfallTimeSeriesChart } from '@/components/charts/RainfallTimeSeriesChart';
import { ChartCard } from '@/components/common/ChartCard';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { EmptyState } from '@/components/common/EmptyState';
import { MetricCard } from '@/components/common/MetricCard';
import { useBackendHealth, useDistrictDetail } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';
import type { DistrictRiskScore } from '@/types/climate';
import { APP_CONFIG } from '@/utils/constants';

interface SoilGridsProps {
  ph_h2o: number | null;
  soc_g_kg: number | null;
  sand_pct: number | null;
  silt_pct: number | null;
  clay_pct: number | null;
  bulk_density_kg_dm3: number | null;
  depth: string;
  source: string;
}

interface StructuredAiBrief {
  headline?: string;
  rainfall_outlook?: string;
  soil_agriculture?: string;
  recommended_action?: string;
}

const RISK_STYLE: Record<DistrictRiskScore['level'], { text: string; bar: string; border: string }> = {
  Low: { text: 'text-[#20D6A0]', bar: 'bg-[#20D6A0]', border: 'border-[#20D6A0]/30' },
  Moderate: { text: 'text-[#F59E0B]', bar: 'bg-[#F59E0B]', border: 'border-[#F59E0B]/30' },
  Elevated: { text: 'text-orange-400', bar: 'bg-orange-400', border: 'border-orange-400/35' },
  High: { text: 'text-[#F43F5E]', bar: 'bg-[#F43F5E]', border: 'border-[#F43F5E]/35' },
};

export function DistrictIntelligencePage() {
  const { districtId = '' } = useParams();
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange, preferences } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const detailQuery = useDistrictDetail(districtId, dateRange, isConnected);
  const detail = isConnected ? detailQuery.data : undefined;
  const precip = detail?.precipitationSummary;
  const hazard = detail?.hazardRisk;
  const clusterProfile = detail?.clusterProfile;

  const [soilGrids, setSoilGrids] = useState<SoilGridsProps | null>(null);
  const [aiBrief, setAiBrief] = useState<string | null>(null);
  const [aiStructured, setAiStructured] = useState<StructuredAiBrief | null>(null);
  const [aiModel, setAiModel] = useState<string | null>(null);
  const [aiBriefLoading, setAiBriefLoading] = useState(false);
  const [aiBriefError, setAiBriefError] = useState<string | null>(null);

  const handleGenerateBrief = useCallback(async () => {
    if (!detail) return;
    setAiBriefLoading(true);
    setAiBriefError(null);
    try {
      const res = await fetch(`${APP_CONFIG.apiBaseUrl}/ai/district-brief`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          district_name: detail.district.name,
          state_name: detail.district.state,
          observed_mm: detail.district.observedRainfallMm,
          normal_mm: detail.district.normalRainfallMm,
          departure_pct: detail.district.departurePct,
          flood_level: hazard?.flood.level ?? null,
          drought_level: hazard?.drought.level ?? null,
          soil_ph: soilGrids?.ph_h2o ?? null,
          soil_soc_g_kg: soilGrids?.soc_g_kg ?? null,
        }),
      });
      const payload = await res.json();
      if (payload?.status === 'ok' && (payload?.structured || payload?.brief)) {
        setAiStructured((payload.structured as StructuredAiBrief | null) ?? null);
        setAiBrief(payload.brief ? String(payload.brief) : null);
        setAiModel(payload.model ? String(payload.model) : null);
      } else {
        setAiBriefError(payload?.message || 'Gemini brief unavailable.');
      }
    } catch (err) {
      setAiBriefError(err instanceof Error ? err.message : 'Failed to reach Gemini API.');
    } finally {
      setAiBriefLoading(false);
    }
  }, [detail, hazard, soilGrids]);

  useEffect(() => {
    if (!isConnected || !detail) return;
    void handleGenerateBrief();
  }, [isConnected, detail?.district.id, dateRange.startDate, dateRange.endDate, soilGrids?.ph_h2o]);

  useEffect(() => {
    const code = detailQuery.data?.district.id || districtId;
    if (!code) return;
    const controller = new AbortController();
    fetch(`${APP_CONFIG.apiBaseUrl}/gee/district/${encodeURIComponent(code)}/soilgrids`, {
      signal: controller.signal,
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((payload) => {
        if (!controller.signal.aborted && payload?.soil) {
          setSoilGrids(payload.soil as SoilGridsProps);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setSoilGrids(null);
      });
    return () => controller.abort();
  }, [detailQuery.data?.district.id, districtId]);

  const readableName = detail?.district.name ?? decodeURIComponent(districtId).replace(/-/g, ' ');
  const unitFactor = preferences.unit === 'cm' ? 0.1 : 1;
  const fmt = (mm: number | null | undefined) =>
    mm !== null && mm !== undefined
      ? `${(mm * unitFactor).toFixed(preferences.unit === 'cm' ? 2 : 1)} ${preferences.unit}`
      : '—';

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <Link
            to="/dashboard/map"
            className="inline-flex items-center gap-1.5 text-xs text-[#91A5BA] hover:text-[#32D9F0] mb-2"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to India Heatmap
          </Link>
          <div className="flex items-center gap-2.5">
            <MapPin className="h-5 w-5 text-[#32D9F0]" />
            <h1 className="font-[var(--font-display)] text-2xl sm:text-3xl font-semibold capitalize text-[#F4F8FC]">
              {readableName}
            </h1>
          </div>
          <p className="mt-1 text-xs text-[#91A5BA]">
            {detail?.district.state
              ? `${detail.district.state} · District Code: ${districtId}`
              : `District Intelligence Dossier · ID: ${districtId}`}
            {detail?.district.area_sq_km ? ` · Area: ${Math.round(detail.district.area_sq_km)} km²` : ''}
            {precip?.season ? ` · Season: ${precip.season}` : ''}
          </p>
        </div>

        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      {/* Period Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Cumulative Observed"
          value={
            detail?.district.observedRainfallMm !== null &&
            detail?.district.observedRainfallMm !== undefined
              ? (detail.district.observedRainfallMm * unitFactor).toFixed(1)
              : null
          }
          unit={preferences.unit}
          statusLabel={isConnected ? 'IMD Period Sum' : 'Offline'}
          accent="cyan"
        />
        <MetricCard
          title="Climatology Normal"
          value={
            detail?.district.normalRainfallMm !== null &&
            detail?.district.normalRainfallMm !== undefined
              ? (detail.district.normalRainfallMm * unitFactor).toFixed(1)
              : null
          }
          unit={preferences.unit}
          statusLabel={isConnected ? 'Baseline Sum' : 'Offline'}
          accent="emerald"
        />
        <MetricCard
          title="Period Departure"
          value={
            detail?.district.departurePct !== null && detail?.district.departurePct !== undefined
              ? `${detail.district.departurePct > 0 ? '+' : ''}${detail.district.departurePct}%`
              : null
          }
          statusLabel={detail?.district.category ?? 'Offline'}
          accent="blue"
        />
        <MetricCard
          title="Climate Cluster"
          value={
            detail?.district.clusterId !== null && detail?.district.clusterId !== undefined
              ? `Cluster ${detail.district.clusterId}`
              : null
          }
          subtitle={clusterProfile?.label}
          statusLabel={isConnected ? 'K-Means (modelvarsha)' : 'Offline'}
          accent="amber"
        />
      </div>

      {/* Daily / Weekly / Monthly / Cumulative Multi-Cadence Breakdown */}
      {precip && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {(
            [
              { title: 'Latest Daily Rain', item: precip.daily, tag: precip.latestDate ?? 'Latest Day' },
              { title: 'Weekly Rainfall', item: precip.weekly, tag: precip.weekly?.source ?? '7-Day' },
              { title: 'Monthly Rainfall', item: precip.monthly, tag: precip.monthly?.source ?? '30-Day' },
              { title: 'Cumulative Window', item: precip.cumulative, tag: `${precip.observationDaysCount} Days` },
            ] as const
          ).map((cadence) => (
            <div key={cadence.title} className="glass-surface rounded-xl p-4 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[#91A5BA] flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5 text-[#32D9F0]" />
                  {cadence.title}
                </span>
                <span className="font-mono text-[10px] text-[#32D9F0]">{cadence.tag}</span>
              </div>
              <div className="font-mono text-xl font-semibold text-[#F4F8FC]">
                {fmt(cadence.item?.actualMm)}
              </div>
              <div className="flex items-center justify-between text-[11px] font-mono text-[#91A5BA] border-t border-white/[0.07] pt-2">
                <span>Normal: {fmt(cadence.item?.normalMm)}</span>
                <span className="text-[#20D6A0]">
                  {cadence.item?.departurePct !== null && cadence.item?.departurePct !== undefined
                    ? `${cadence.item.departurePct > 0 ? '+' : ''}${cadence.item.departurePct}%`
                    : '—'}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Flood & Drought Chances + Hydro-Climatic Micro Indicators */}
      {hazard && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6">
            <ChartCard
              title="Flood & Drought Likelihood Indicators"
              description={hazard.methodologyNote}
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className={`rounded-xl border bg-white/[0.02] p-4 space-y-3 ${RISK_STYLE[hazard.flood.level].border}`}>
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#F4F8FC]">
                      <Waves className="h-4 w-4 text-[#32D9F0]" />
                      Flood / Excess Risk
                    </span>
                    <span className={`font-mono text-xs font-semibold ${RISK_STYLE[hazard.flood.level].text}`}>
                      {hazard.flood.level} ({hazard.flood.scorePct}%)
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${RISK_STYLE[hazard.flood.level].bar}`}
                      style={{ width: `${Math.max(4, hazard.flood.scorePct)}%` }}
                    />
                  </div>
                  <ul className="space-y-1 text-xs text-[#91A5BA] list-disc pl-4">
                    {hazard.flood.drivers.map((drv) => (
                      <li key={drv}>{drv}</li>
                    ))}
                  </ul>
                </div>

                <div className={`rounded-xl border bg-white/[0.02] p-4 space-y-3 ${RISK_STYLE[hazard.drought.level].border}`}>
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#F4F8FC]">
                      <Flame className="h-4 w-4 text-[#F59E0B]" />
                      Drought / Deficit Risk
                    </span>
                    <span className={`font-mono text-xs font-semibold ${RISK_STYLE[hazard.drought.level].text}`}>
                      {hazard.drought.level} ({hazard.drought.scorePct}%)
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${RISK_STYLE[hazard.drought.level].bar}`}
                      style={{ width: `${Math.max(4, hazard.drought.scorePct)}%` }}
                    />
                  </div>
                  <ul className="space-y-1 text-xs text-[#91A5BA] list-disc pl-4">
                    {hazard.drought.drivers.map((drv) => (
                      <li key={drv}>{drv}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </ChartCard>
          </div>

          {precip && (
            <div className="lg:col-span-6">
              <ChartCard
                title="District Hydro-Climatic Diagnostics"
                description="Observed spell lengths, peak single-day intensity, and variability statistics"
              >
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                    <div className="text-[#91A5BA]">Peak Daily Rain</div>
                    <div className="mt-1 font-mono font-semibold text-[#32D9F0]">
                      {fmt(precip.peakDailyMm)}
                    </div>
                    <div className="text-[10px] font-mono text-[#91A5BA]">
                      {precip.peakDailyDate ?? '—'}
                    </div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                    <div className="text-[#91A5BA]">Mean Daily Rain</div>
                    <div className="mt-1 font-mono font-semibold text-[#F4F8FC]">
                      {fmt(precip.meanDailyMm)}
                    </div>
                    <div className="text-[10px] font-mono text-[#91A5BA]">
                      Across {precip.observationDaysCount} obs
                    </div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                    <div className="text-[#91A5BA]">Rainy vs Dry Days</div>
                    <div className="mt-1 font-mono font-semibold text-[#20D6A0]">
                      {precip.rainyDaysCount} wet / {precip.dryDaysCount} dry
                    </div>
                    <div className="text-[10px] font-mono text-[#91A5BA]">Threshold: 2.5 mm/day</div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                    <div className="text-[#91A5BA]">Consecutive Dry</div>
                    <div className="mt-1 font-mono font-semibold text-[#F59E0B]">
                      {precip.consecutiveDryDays} days
                    </div>
                    <div className="text-[10px] font-mono text-[#91A5BA]">
                      Wet streak: {precip.consecutiveWetDays} days
                    </div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                    <div className="text-[#91A5BA]">Heavy Rain Days</div>
                    <div className="mt-1 font-mono font-semibold text-[#F43F5E]">
                      {precip.heavyRainDaysCount} days
                    </div>
                    <div className="text-[10px] font-mono text-[#91A5BA]">&gt;= 64.5 mm/day</div>
                  </div>
                  <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                    <div className="text-[#91A5BA]">Variability (CV)</div>
                    <div className="mt-1 font-mono font-semibold text-[#F4F8FC]">
                      {precip.variabilityCv ?? '—'}
                    </div>
                    <div className="text-[10px] font-mono text-[#91A5BA]">
                      90d Sum: {fmt(precip.rolling90dMm)}
                    </div>
                  </div>
                </div>
              </ChartCard>
            </div>
          )}
        </div>
      )}

      {isConnected && detail && (
        <div className="rounded-2xl border border-[#32D9F0]/25 bg-gradient-to-br from-[#081626]/95 via-[#091b30]/85 to-[#050914]/95 p-5 sm:p-6 shadow-[0_0_40px_rgba(50,217,240,0.06)]">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#32D9F0]/15 border border-[#32D9F0]/30 text-[#32D9F0]">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-mono uppercase tracking-[0.16em] text-[#32D9F0]">
                    VARSHAAI Intelligence Synthesis
                  </span>
                  {aiModel && (
                    <span className="rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] font-mono text-[#91A5BA]">
                      {aiModel}
                    </span>
                  )}
                </div>
                <h2 className="font-[var(--font-display)] text-base sm:text-lg font-semibold text-[#F4F8FC]">
                  {aiStructured?.headline ?? `Climate & Agro-Risk Assessment · ${readableName}`}
                </h2>
              </div>
            </div>

            <button
              type="button"
              disabled={aiBriefLoading}
              onClick={() => void handleGenerateBrief()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-[#F4F8FC] hover:border-[#32D9F0]/40 hover:bg-[#32D9F0]/10 disabled:opacity-50 transition-colors cursor-pointer"
            >
              <RefreshCw className={`h-3.5 w-3.5 text-[#32D9F0] ${aiBriefLoading ? 'animate-spin' : ''}`} />
              {aiBriefLoading ? 'Synthesizing...' : 'Regenerate'}
            </button>
          </div>

          {aiBriefLoading && !aiStructured && !aiBrief ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-20 rounded-xl bg-white/[0.03] border border-white/5 animate-pulse" />
              ))}
            </div>
          ) : aiStructured ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl border border-white/10 bg-[#050914]/60 p-3.5 space-y-1.5">
                <div className="text-[10px] font-mono uppercase tracking-wider text-[#32D9F0]">
                  Rainfall & Hazard Outlook
                </div>
                <p className="text-[#F4F8FC]/90 leading-relaxed">{aiStructured.rainfall_outlook}</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-[#050914]/60 p-3.5 space-y-1.5">
                <div className="text-[10px] font-mono uppercase tracking-wider text-[#20D6A0]">
                  Soil & Crop Readiness
                </div>
                <p className="text-[#F4F8FC]/90 leading-relaxed">{aiStructured.soil_agriculture}</p>
              </div>
              <div className="rounded-xl border border-[#20D6A0]/25 bg-[#20D6A0]/[0.05] p-3.5 space-y-1.5">
                <div className="text-[10px] font-mono uppercase tracking-wider text-[#20D6A0]">
                  Recommended Action
                </div>
                <p className="text-[#F4F8FC] leading-relaxed">{aiStructured.recommended_action}</p>
              </div>
            </div>
          ) : aiBrief ? (
            <p className="text-xs sm:text-sm text-[#F4F8FC]/90 leading-relaxed">{aiBrief}</p>
          ) : aiBriefError ? (
            <p className="text-xs text-amber-300 leading-relaxed">{aiBriefError}</p>
          ) : null}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-8">
          <ChartCard
            title="District Rainfall History vs Normal"
            description={`Daily observed rainfall vs climatological normal for ${readableName}`}
          >
            <RainfallTimeSeriesChart
              data={detail?.timeSeries}
              isLoading={detailQuery.isLoading}
              isError={detailQuery.isError}
              errorMessage={detailQuery.error?.message}
              onRetry={() => void detailQuery.refetch()}
              backendStatus={connectionState}
              endpoint={`GET /districts/${districtId}`}
              unit={preferences.unit}
            />
          </ChartCard>
        </div>

        <div className="xl:col-span-4 space-y-6">
          {clusterProfile && (
            <ChartCard
              title={`Regime: ${clusterProfile.label}`}
              description={clusterProfile.description}
              headerRight={<Layers className="h-4 w-4 text-[#437CFF]" />}
            >
              <div className="grid grid-cols-3 gap-2 text-xs font-mono">
                <div className="rounded-lg bg-white/[0.02] border border-white/10 p-2.5">
                  <div className="text-[10px] text-[#91A5BA]">Wet Days</div>
                  <div className="mt-0.5 text-[#20D6A0]">
                    {clusterProfile.wetDayFractionPct !== null
                      ? `${clusterProfile.wetDayFractionPct}%`
                      : '—'}
                  </div>
                </div>
                <div className="rounded-lg bg-white/[0.02] border border-white/10 p-2.5">
                  <div className="text-[10px] text-[#91A5BA]">95th %ile</div>
                  <div className="mt-0.5 text-[#32D9F0]">{fmt(clusterProfile.p95DailyMm)}</div>
                </div>
                <div className="rounded-lg bg-white/[0.02] border border-white/10 p-2.5">
                  <div className="text-[10px] text-[#91A5BA]">Max Dry</div>
                  <div className="mt-0.5 text-[#F59E0B]">
                    {clusterProfile.historicalMaxDryStreak ?? '—'}d
                  </div>
                </div>
              </div>
            </ChartCard>
          )}

          <ChartCard
            title="Agro-Climatic Summary"
            description="District seasonal moisture & sowing status"
            headerRight={<Droplets className="h-4 w-4 text-[#20D6A0]" />}
          >
            {isConnected && detail?.agriculture ? (
              <div className="space-y-3 text-xs">
                <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                  <div className="text-[#91A5BA]">Active Season</div>
                  <div className="mt-1 font-semibold text-[#F4F8FC]">
                    {detail.agriculture.season}
                  </div>
                </div>
                <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                  <div className="text-[#91A5BA]">Sowing Window Status</div>
                  <div className="mt-1 text-[#20D6A0]">{detail.agriculture.sowingWindowStatus}</div>
                </div>
                <p className="text-[#91A5BA] leading-relaxed">{detail.agriculture.advisory}</p>
                {soilGrids && (
                  <div className="pt-2 border-t border-white/10">
                    <div className="text-[10px] font-mono uppercase tracking-[0.14em] text-[#32D9F0] mb-1">
                      GEE SoilGrids 250m ({soilGrids.depth} topsoil)
                    </div>
                    <p className="text-[10px] text-[#91A5BA] mb-2">
                      Satellite-derived soil properties indicating acidity, organic fertility, and water-holding capacity.
                    </p>
                    <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                      <div className="rounded bg-white/[0.02] border border-white/10 p-2">
                        <div className="text-[10px] text-[#91A5BA]">Soil pH (H₂O)</div>
                        <div className="text-[#F4F8FC]">{soilGrids.ph_h2o !== null ? `${soilGrids.ph_h2o} pH` : '—'}</div>
                      </div>
                      <div className="rounded bg-white/[0.02] border border-white/10 p-2">
                        <div className="text-[10px] text-[#91A5BA]">Organic Carbon</div>
                        <div className="text-[#20D6A0]">{soilGrids.soc_g_kg !== null ? `${soilGrids.soc_g_kg} g/kg` : '—'}</div>
                      </div>
                      <div className="rounded bg-white/[0.02] border border-white/10 p-2">
                        <div className="text-[10px] text-[#91A5BA]">Clay / Sand</div>
                        <div className="text-[#32D9F0]">
                          {soilGrids.clay_pct ?? '—'}% / {soilGrids.sand_pct ?? '—'}%
                        </div>
                      </div>
                      <div className="rounded bg-white/[0.02] border border-white/10 p-2">
                        <div className="text-[10px] text-[#91A5BA]">Bulk Density</div>
                        <div className="text-[#F4F8FC]">
                          {soilGrids.bulk_density_kg_dm3 !== null ? `${soilGrids.bulk_density_kg_dm3} kg/dm³` : '—'}
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <EmptyState
                icon={<Sprout className="h-5 w-5" />}
                title="District Advisory Offline"
                description="Agro-climatic indicators populate once the backend connection is active."
              />
            )}
          </ChartCard>

          <ChartCard
            title="Detected Anomalies"
            description="Flagged events inside the selected window"
          >
            {detail?.anomalies && detail.anomalies.length > 0 ? (
              <div className="space-y-2.5">
                {detail.anomalies.slice(0, 5).map((a) => (
                  <div
                    key={a.id}
                    className="rounded-lg border border-white/10 bg-white/[0.02] p-2.5 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-mono text-[11px]">
                      <span className="inline-flex items-center gap-1 text-[#F43F5E]">
                        <AlertTriangle className="h-3 w-3" />
                        {a.severity.toUpperCase()}
                      </span>
                      <span className="text-[#91A5BA]">{a.date}</span>
                    </div>
                    <div className="text-[#91A5BA]">{a.summary}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-[#91A5BA] py-4 text-center">
                No anomalies flagged in this date range.
              </div>
            )}
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
