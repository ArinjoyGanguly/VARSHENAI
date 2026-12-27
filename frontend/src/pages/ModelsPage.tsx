import { Cpu } from 'lucide-react';
import { ChartCard } from '@/components/common/ChartCard';
import { MetricCard } from '@/components/common/MetricCard';
import { ModelStatusCard } from '@/components/common/ModelStatusCard';
import {
  useBackendHealth,
  useModelsQuery,
  useModelvarshaDetails,
} from '@/hooks/useClimateQueries';
import { ML_PIPELINE_MODELS } from '@/utils/constants';

export function ModelsPage() {
  const { connectionState } = useBackendHealth();
  const isConnected = connectionState === 'connected';
  const modelsQuery = useModelsQuery(isConnected);
  const modelvarsha = useModelvarshaDetails(isConnected);

  const models =
    isConnected && modelsQuery.data && modelsQuery.data.length > 0
      ? modelsQuery.data
      : ML_PIPELINE_MODELS;

  const readyCount = models.filter((m) => m.status === 'ready').length;

  const xgbTest = (modelvarsha.data?.xgboost_metrics as Record<string, Record<string, number>> | undefined)?.test;
  const rfTest = (modelvarsha.data?.random_forest_metrics as Record<string, Record<string, number>> | undefined)?.test;
  const baselines = (modelvarsha.data?.xgboost_metrics as Record<string, Record<string, Record<string, number>>> | undefined)?.baselines_test;

  return (
    <div className="space-y-6">
      <div>
        <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#437CFF]">
          Model Registry · modelvarsha
        </span>
        <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
          Machine Learning Models &amp; Diagnostics
        </h1>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Registered Algorithms"
          value={models.length}
          subtitle="IF · K-Means · RF · XGBoost · PCA"
          accent="blue"
          icon={<Cpu className="h-4 w-4" />}
        />
        <MetricCard
          title="Trained & Active"
          value={readyCount}
          statusLabel={isConnected ? 'Artifacts Loaded' : 'Offline'}
          accent="emerald"
        />
        <MetricCard
          title="Training Matrix"
          value={modelvarsha.data?.available ? '8.91M Obs' : 'Offline'}
          subtitle="2021–2025 IMD 0.25° Grid + 728 Districts"
          accent="cyan"
        />
      </div>

      {xgbTest && rfTest && (
        <ChartCard
          title="2025 Chronological Test Holdout Benchmark"
          description="Out-of-sample regression performance across 1,806,896 daily grid observations (modelvarsha)"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 font-mono text-[11px] uppercase text-[#91A5BA]">
                  <th className="py-2.5 pr-4">Model / Baseline</th>
                  <th className="py-2.5 px-4">Test MAE</th>
                  <th className="py-2.5 px-4">Test RMSE</th>
                  <th className="py-2.5 pl-4">Test R²</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                <tr>
                  <td className="py-2.5 pr-4 font-semibold text-[#32D9F0]">XGBRegressor (modelvarsha)</td>
                  <td className="py-2.5 px-4 font-mono text-[#F4F8FC]">{xgbTest.mae?.toFixed(4)} mm</td>
                  <td className="py-2.5 px-4 font-mono text-[#F4F8FC]">{xgbTest.rmse?.toFixed(4)} mm</td>
                  <td className="py-2.5 pl-4 font-mono text-[#20D6A0]">{xgbTest.r2?.toFixed(4)}</td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-semibold text-[#20D6A0]">RandomForestRegressor (modelvarsha)</td>
                  <td className="py-2.5 px-4 font-mono text-[#F4F8FC]">{rfTest.mae?.toFixed(4)} mm</td>
                  <td className="py-2.5 px-4 font-mono text-[#F4F8FC]">{rfTest.rmse?.toFixed(4)} mm</td>
                  <td className="py-2.5 pl-4 font-mono text-[#20D6A0]">{rfTest.r2?.toFixed(4)}</td>
                </tr>
                {baselines?.train_climatology && (
                  <tr>
                    <td className="py-2.5 pr-4 text-[#91A5BA]">Baseline: Train Climatology</td>
                    <td className="py-2.5 px-4 font-mono text-[#91A5BA]">
                      {baselines.train_climatology.mae?.toFixed(4)} mm
                    </td>
                    <td className="py-2.5 px-4 font-mono text-[#91A5BA]">
                      {baselines.train_climatology.rmse?.toFixed(4)} mm
                    </td>
                    <td className="py-2.5 pl-4 font-mono text-[#91A5BA]">
                      {baselines.train_climatology.r2?.toFixed(4)}
                    </td>
                  </tr>
                )}
                {baselines?.persistence_rain_t && (
                  <tr>
                    <td className="py-2.5 pr-4 text-[#91A5BA]">Baseline: Persistence (t-1)</td>
                    <td className="py-2.5 px-4 font-mono text-[#91A5BA]">
                      {baselines.persistence_rain_t.mae?.toFixed(4)} mm
                    </td>
                    <td className="py-2.5 px-4 font-mono text-[#91A5BA]">
                      {baselines.persistence_rain_t.rmse?.toFixed(4)} mm
                    </td>
                    <td className="py-2.5 pl-4 font-mono text-[#F43F5E]">
                      {baselines.persistence_rain_t.r2?.toFixed(4)}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </ChartCard>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {models.map((model) => (
          <ModelStatusCard key={model.id} model={model} />
        ))}
      </div>
    </div>
  );
}
