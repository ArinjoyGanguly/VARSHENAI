import { useState } from 'react';
import { CheckCircle2, Download, FileSpreadsheet, FileText } from 'lucide-react';
import { ChartCard } from '@/components/common/ChartCard';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { useBackendHealth } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';
import { climateApi } from '@/services/climateApi';
import { APP_CONFIG } from '@/utils/constants';

export function ReportsPage() {
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange } = useDashboardPreferences();
  const [scope, setScope] = useState<'national' | 'state' | 'district'>('national');
  const [targetName, setTargetName] = useState('');
  const [exportFormat, setExportFormat] = useState<'json' | 'csv'>('json');
  const [includeAnomalies, setIncludeAnomalies] = useState(true);
  const [includeForecast, setIncludeForecast] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const isConnected = connectionState === 'connected';

  const triggerDownload = (content: string, filename: string, mime: string) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleGenerateBrief = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isConnected) {
      setStatusMessage('Backend API is offline. Start the FastAPI server to export live rainfall records.');
      return;
    }

    setIsExporting(true);
    setStatusMessage(null);

    try {
      const stateFilter = scope === 'state' && targetName.trim() ? targetName.trim() : undefined;
      const [analytics, anomalies, modelvarsha] = await Promise.all([
        climateApi.getRainfallAnalytics(dateRange, stateFilter, 'daily'),
        includeAnomalies ? climateApi.getAnomalies(dateRange) : Promise.resolve([]),
        includeForecast ? climateApi.getModelvarshaDetails() : Promise.resolve(null),
      ]);

      const filteredSeries = analytics.series ?? [];

      if (exportFormat === 'csv') {
        const header = 'date,observed_mm,normal_mm';
        const rows = filteredSeries.map(
          (pt) => `${pt.date},${pt.observedMm ?? ''},${pt.normalMm ?? ''}`
        );
        triggerDownload(
          [header, ...rows].join('\n'),
          `varshaai-rainfall-brief-${dateRange.startDate}-to-${dateRange.endDate}.csv`,
          'text/csv;charset=utf-8;'
        );
        setStatusMessage(`Exported ${filteredSeries.length} daily series rows to CSV.`);
      } else {
        const payload = {
          generatedAt: new Date().toISOString(),
          platform: APP_CONFIG.name,
          scope,
          target: targetName.trim() || 'All Monitored Regions',
          dateRange: { start: dateRange.startDate, end: dateRange.endDate },
          periodSummary: {
            periodTotalMm: analytics.periodTotalMm,
            climatologyNormalMm: analytics.climatologyNormalMm,
            departurePct: analytics.departurePct,
          },
          analyticsRowsCount: filteredSeries.length,
          dailySeries: filteredSeries,
          ...(includeAnomalies ? { anomalyEventsCount: anomalies.length, anomalies: anomalies.slice(0, 50) } : {}),
          ...(includeForecast && modelvarsha
            ? {
                modelvarshaBenchmarks: {
                  xgboost: (modelvarsha.xgboost_metrics as Record<string, unknown>)?.test ?? null,
                  randomForest:
                    (modelvarsha.random_forest_metrics as Record<string, unknown>)?.test ?? null,
                  isolationForest:
                    (modelvarsha.isolation_forest_metrics as Record<string, unknown>)?.overall ??
                    null,
                },
              }
            : {}),
        };
        triggerDownload(
          JSON.stringify(payload, null, 2),
          `varshaai-climate-brief-${dateRange.startDate}.json`,
          'application/json'
        );
        setStatusMessage(
          `Downloaded structured climate briefing (${filteredSeries.length} observations${
            includeAnomalies ? `, ${Math.min(anomalies.length, 50)} anomalies` : ''
          }).`
        );
      }
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : 'Failed to compile live report.');
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#32D9F0]">
            Climate Briefings
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            Automated Climate Report Generator
          </h1>
        </div>
        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7">
          <ChartCard
            title="Configure Climate Intelligence Brief"
            description="Compile verified database observations, anomaly summaries, and modelvarsha diagnostics"
          >
            <form onSubmit={(e) => void handleGenerateBrief(e)} className="space-y-5">
              <div>
                <label className="block text-xs font-medium text-[#91A5BA] mb-2">
                  Geographic Scope
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {(['national', 'state', 'district'] as const).map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setScope(s)}
                      className={`rounded-lg border px-3 py-2 text-xs font-medium capitalize transition-colors cursor-pointer ${
                        scope === s
                          ? 'border-[#32D9F0]/45 bg-[#32D9F0]/15 text-[#32D9F0]'
                          : 'border-white/10 bg-[#050914] text-[#91A5BA] hover:text-[#F4F8FC]'
                      }`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>

              {scope !== 'national' && (
                <div>
                  <label className="block text-xs font-medium text-[#91A5BA] mb-2">
                    Target {scope === 'state' ? 'State Name' : 'Region / District Label'}
                  </label>
                  <input
                    type="text"
                    value={targetName}
                    onChange={(e) => setTargetName(e.target.value)}
                    placeholder={scope === 'state' ? 'e.g., Maharashtra, Kerala' : 'e.g., Pune, Wayanad'}
                    className="w-full rounded-lg border border-white/10 bg-[#050914] px-3 py-2 text-xs text-[#F4F8FC] placeholder:text-[#91A5BA]/60 focus:border-[#32D9F0]/50 focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-[#91A5BA] mb-2">
                  Export Format
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setExportFormat('json')}
                    className={`inline-flex items-center justify-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-colors cursor-pointer ${
                      exportFormat === 'json'
                        ? 'border-[#32D9F0]/45 bg-[#32D9F0]/15 text-[#32D9F0]'
                        : 'border-white/10 bg-[#050914] text-[#91A5BA] hover:text-[#F4F8FC]'
                    }`}
                  >
                    <FileText className="h-3.5 w-3.5" />
                    Structured JSON Brief
                  </button>
                  <button
                    type="button"
                    onClick={() => setExportFormat('csv')}
                    className={`inline-flex items-center justify-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-colors cursor-pointer ${
                      exportFormat === 'csv'
                        ? 'border-[#20D6A0]/45 bg-[#20D6A0]/15 text-[#20D6A0]'
                        : 'border-white/10 bg-[#050914] text-[#91A5BA] hover:text-[#F4F8FC]'
                    }`}
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5" />
                    Daily Series CSV
                  </button>
                </div>
              </div>

              <div className="space-y-2.5">
                <span className="block text-xs font-medium text-[#91A5BA]">Included Modules</span>
                <label className="flex items-center gap-2.5 text-xs text-[#F4F8FC] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeAnomalies}
                    onChange={(e) => setIncludeAnomalies(e.target.checked)}
                    className="accent-[#32D9F0]"
                  />
                  Include Isolation Forest Anomaly Summary
                </label>
                <label className="flex items-center gap-2.5 text-xs text-[#F4F8FC] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeForecast}
                    onChange={(e) => setIncludeForecast(e.target.checked)}
                    className="accent-[#32D9F0]"
                  />
                  Include XGBoost / Random Forest Evaluation Benchmarks
                </label>
              </div>

              <button
                type="submit"
                disabled={isExporting}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#32D9F0] to-[#437CFF] px-5 py-2.5 text-xs font-semibold text-[#050914] hover:brightness-110 transition-all cursor-pointer disabled:opacity-50"
              >
                <Download className="h-4 w-4" />
                {isExporting ? 'Compiling Briefing...' : `Export ${exportFormat.toUpperCase()} Report`}
              </button>

              {statusMessage && (
                <div className="inline-flex items-center gap-2 rounded-lg border border-[#20D6A0]/25 bg-[#20D6A0]/10 p-3 text-xs text-[#F4F8FC] w-full">
                  <CheckCircle2 className="h-4 w-4 text-[#20D6A0] shrink-0" />
                  <span>{statusMessage}</span>
                </div>
              )}
            </form>
          </ChartCard>
        </div>

        <div className="lg:col-span-5">
          <ChartCard
            title="Report Payload Summary"
            description="Live parameters included in your generated artifact"
          >
            <div className="rounded-xl border border-white/10 bg-[#050914]/80 p-4 font-mono text-xs text-[#91A5BA] space-y-2.5">
              <div className="flex items-center gap-2 text-[#32D9F0] pb-2 border-b border-white/10">
                <FileText className="h-4 w-4" />
                <span>VARSHAAI_CLIMATE_BRIEF</span>
              </div>
              <div>Scope: {scope.toUpperCase()}</div>
              <div>Target: {targetName.trim() || 'All Monitored Regions'}</div>
              <div>
                Window: {dateRange.startDate} → {dateRange.endDate}
              </div>
              <div>Format: {exportFormat.toUpperCase()}</div>
              <div>Anomalies: {includeAnomalies ? 'Included' : 'Omitted'}</div>
              <div>ML Diagnostics: {includeForecast ? 'Included' : 'Omitted'}</div>
            </div>
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
