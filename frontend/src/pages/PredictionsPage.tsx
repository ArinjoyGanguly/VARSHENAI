import { useMemo, useState } from 'react';
import { BarChart3, Cpu, MapPin, TrendingUp } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { RainfallTimeSeriesChart } from '@/components/charts/RainfallTimeSeriesChart';
import { ChartCard } from '@/components/common/ChartCard';
import { MetricCard } from '@/components/common/MetricCard';
import {
  useBackendHealth,
  useDistrictSearch,
  useModelvarshaDetails,
  usePredictions,
} from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

const HORIZONS = [
  { days: 1, label: 'Next-Day (Model)' },
  { days: 7, label: '7-Day Horizon' },
  { days: 14, label: '14-Day Horizon' },
  { days: 30, label: '30-Day Horizon' },
];

export function PredictionsPage() {
  const [horizonDays, setHorizonDays] = useState(1);
  const [districtFilter, setDistrictFilter] = useState('');
  const [modelType, setModelType] = useState<'xgboost' | 'random_forest'>('xgboost');
  const { connectionState } = useBackendHealth();
  const { preferences } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const districtsQuery = useDistrictSearch('', undefined, isConnected);
  const predictions = usePredictions(
    horizonDays,
    districtFilter.trim() || undefined,
    modelType,
    isConnected
  );
  const modelvarsha = useModelvarshaDetails(isConnected);

  const activeRecord = isConnected ? predictions.data?.[0] : undefined;

  const featureImportances = useMemo(() => {
    const raw =
      modelType === 'xgboost'
        ? modelvarsha.data?.xgboost_feature_importances
        : modelvarsha.data?.random_forest_feature_importances;
    return (raw ?? []).slice(0, 12).map((item) => ({
      feature: item.feature.replace(/_/g, ' '),
      importancePct: Number((item.importance * 100).toFixed(2)),
    }));
  }, [modelType, modelvarsha.data]);

  const evalMetrics = useMemo(() => {
    const block =
      modelType === 'xgboost'
        ? (modelvarsha.data?.xgboost_metrics as Record<string, unknown> | undefined)
        : (modelvarsha.data?.random_forest_metrics as Record<string, unknown> | undefined);
    const test = (block?.test ?? {}) as Record<string, number | undefined>;
    const baselines = (block?.baselines_test ?? {}) as Record<
      string,
      { rmse?: number; r2?: number } | undefined
    >;
    return {
      mae: test.mae,
      rmse: test.rmse ?? activeRecord?.testRmseMm,
      r2: test.r2 ?? activeRecord?.testR2,
      persistenceRmse: baselines.persistence_rain_t?.rmse,
      climatologyRmse: baselines.train_climatology?.rmse,
    };
  }, [modelType, modelvarsha.data, activeRecord]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#32D9F0]">
            Predictive Intelligence · modelvarsha
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            Rainfall Prediction Center
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-white/10 bg-[#081626]/70 p-0.5">
            {(
              [
                { id: 'xgboost', label: 'XGBoost' },
                { id: 'random_forest', label: 'Random Forest' },
              ] as const
            ).map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setModelType(m.id)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  modelType === m.id
                    ? 'bg-[#32D9F0]/20 text-[#32D9F0]'
                    : 'text-[#91A5BA] hover:text-[#F4F8FC]'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <div className="inline-flex flex-wrap items-center gap-1.5">
            {HORIZONS.map((h) => (
              <button
                key={h.days}
                type="button"
                onClick={() => setHorizonDays(h.days)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  horizonDays === h.days
                    ? 'border-[#32D9F0]/45 bg-[#32D9F0]/15 text-[#32D9F0]'
                    : 'border-white/10 bg-[#081626]/70 text-[#91A5BA] hover:text-[#F4F8FC]'
                }`}
              >
                {h.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="glass-surface rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 text-xs text-[#91A5BA]">
          <span className="inline-flex items-center gap-1.5 text-[#F4F8FC] font-medium">
            <MapPin className="h-3.5 w-3.5 text-[#32D9F0]" />
            District Scope:
          </span>
          <select
            value={districtFilter}
            onChange={(e) => setDistrictFilter(e.target.value)}
            aria-label="Select district for prediction"
            className="rounded-lg border border-white/10 bg-[#050914] px-3 py-1.5 text-xs text-[#F4F8FC] focus:border-[#32D9F0]/50 focus:outline-none min-w-[220px]"
          >
            <option value="">National 2025 Holdout Sample (All-India Grid)</option>
            {(districtsQuery.data ?? []).slice(0, 120).map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.state})
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[#91A5BA]">
          <span>
            2025 Test MAE:{' '}
            <strong className="text-[#20D6A0]">
              {evalMetrics.mae !== undefined ? `${evalMetrics.mae.toFixed(2)} mm` : '—'}
            </strong>
          </span>
          <span>·</span>
          <span>
            RMSE:{' '}
            <strong className="text-[#32D9F0]">
              {evalMetrics.rmse !== undefined ? `${evalMetrics.rmse.toFixed(2)} mm` : '—'}
            </strong>
          </span>
          <span>·</span>
          <span>
            R²:{' '}
            <strong className="text-[#F4F8FC]">
              {evalMetrics.r2 !== undefined ? evalMetrics.r2.toFixed(3) : '—'}
            </strong>
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Next-Day Prediction"
          value={
            activeRecord?.predictedRainfallMm !== undefined
              ? `${activeRecord.predictedRainfallMm}`
              : null
          }
          unit={preferences.unit}
          subtitle={
            activeRecord?.uncertaintyLowerMm !== undefined &&
            activeRecord?.uncertaintyUpperMm !== undefined
              ? `Uncertainty range: ${activeRecord.uncertaintyLowerMm} – ${activeRecord.uncertaintyUpperMm} mm`
              : undefined
          }
          statusLabel={activeRecord?.baseObservationDate ?? (isConnected ? 'Ready' : 'Offline')}
          accent="cyan"
          icon={<TrendingUp className="h-4 w-4" />}
        />
        <MetricCard
          title="Active Model"
          value={activeRecord?.model ?? (modelType === 'xgboost' ? 'XGBRegressor' : 'RandomForest')}
          subtitle="27 lagged spatial-temporal features"
          statusLabel={isConnected ? 'Trained' : 'Offline'}
          accent="blue"
          icon={<Cpu className="h-4 w-4" />}
        />
        <MetricCard
          title="Target District"
          value={activeRecord?.districtName ?? 'India 0.25° Test Grid'}
          statusLabel={`${horizonDays}d Window`}
          accent="emerald"
        />
        <MetricCard
          title="vs Climatology Baseline"
          value={
            evalMetrics.rmse !== undefined && evalMetrics.climatologyRmse !== undefined
              ? `-${(evalMetrics.climatologyRmse - evalMetrics.rmse).toFixed(2)}`
              : null
          }
          unit="mm RMSE"
          subtitle={
            evalMetrics.persistenceRmse !== undefined
              ? `Persistence RMSE: ${evalMetrics.persistenceRmse.toFixed(2)} mm`
              : 'Outperforms climatology & persistence'
          }
          accent="amber"
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7">
          <ChartCard
            title="Actual vs Predicted Rainfall Trajectory"
            description={
              activeRecord?.confidenceNote ??
              'Chronological model predictions with empirical residual interval'
            }
          >
            <RainfallTimeSeriesChart
              data={activeRecord?.series}
              isLoading={predictions.isLoading}
              isError={predictions.isError}
              errorMessage={predictions.error?.message}
              onRetry={() => void predictions.refetch()}
              backendStatus={connectionState}
              endpoint={`GET /predictions?horizon_days=${horizonDays}&model_type=${modelType}`}
              unit={preferences.unit}
              showForecastBand
            />
          </ChartCard>
        </div>

        <div className="xl:col-span-5">
          <ChartCard
            title="Top Predictive Drivers"
            description={`Normalized feature importance (${modelType === 'xgboost' ? 'XGBoost' : 'Random Forest'})`}
            headerRight={<BarChart3 className="h-4 w-4 text-[#32D9F0]" />}
          >
            {featureImportances.length > 0 ? (
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={featureImportances}
                    layout="vertical"
                    margin={{ top: 4, right: 18, left: 10, bottom: 4 }}
                  >
                    <CartesianGrid stroke="rgba(145,165,186,0.08)" horizontal={false} />
                    <XAxis
                      type="number"
                      tick={{ fill: '#91A5BA', fontSize: 11 }}
                      unit="%"
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      type="category"
                      dataKey="feature"
                      width={130}
                      tick={{ fill: '#F4F8FC', fontSize: 11 }}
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
                      formatter={(val) => [`${val}%`, 'Importance']}
                    />
                    <Bar dataKey="importancePct" fill="#32D9F0" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-80 flex items-center justify-center text-xs text-[#91A5BA]">
                Feature importance vectors will display when backend model metadata loads.
              </div>
            )}
          </ChartCard>
        </div>
      </div>
    </div>
  );
}
