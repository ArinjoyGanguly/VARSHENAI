import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import type { BackendConnectionState, RainfallTimeSeriesPoint } from '@/types/climate';

interface RainfallTimeSeriesChartProps {
  data?: RainfallTimeSeriesPoint[];
  isLoading: boolean;
  isError: boolean;
  errorMessage?: string;
  onRetry?: () => void;
  backendStatus: BackendConnectionState;
  endpoint: string;
  unit?: 'mm' | 'cm';
  showForecastBand?: boolean;
}

export function RainfallTimeSeriesChart({
  data,
  isLoading,
  isError,
  errorMessage,
  onRetry,
  backendStatus,
  endpoint,
  unit = 'mm',
  showForecastBand = false,
}: RainfallTimeSeriesChartProps) {
  if (isLoading && backendStatus === 'connected') {
    return <LoadingSkeleton lines={5} heightClass="h-8" className="py-4" />;
  }

  if (backendStatus !== 'connected') {
    return (
      <EmptyState
        icon={<BarChart3 className="h-5 w-5" />}
        title="Awaiting Live Rainfall Time Series"
        description="Charts remain intentionally unpopulated until the backend climate API supplies verified observations. No mock or fabricated precipitation curves are rendered."
        endpoint={endpoint}
      />
    );
  }

  if (isError) {
    return (
      <ErrorState
        message={errorMessage ?? 'Failed to retrieve rainfall time series from API.'}
        onRetry={onRetry}
      />
    );
  }

  if (!data || data.length === 0) {
    return (
      <EmptyState
        icon={<BarChart3 className="h-5 w-5" />}
        title="No Observations in Selected Range"
        description="The backend responded successfully, but no rainfall records matched the selected date range and filter."
        endpoint={endpoint}
      />
    );
  }

  const factor = unit === 'cm' ? 0.1 : 1;
  const normalizedData = data.map((pt) => ({
    ...pt,
    observed: pt.observedMm !== null ? Number((pt.observedMm * factor).toFixed(2)) : null,
    normal: pt.normalMm !== null ? Number((pt.normalMm * factor).toFixed(2)) : null,
    predicted:
      pt.predictedMm !== undefined && pt.predictedMm !== null
        ? Number((pt.predictedMm * factor).toFixed(2))
        : null,
    upper:
      pt.upperBoundMm !== undefined && pt.upperBoundMm !== null
        ? Number((pt.upperBoundMm * factor).toFixed(2))
        : null,
  }));

  return (
    <div className="h-[290px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={normalizedData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="rgba(145,165,186,0.12)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="date"
            stroke="#91A5BA"
            tick={{ fill: '#91A5BA', fontSize: 11 }}
            tickLine={false}
          />
          <YAxis
            stroke="#91A5BA"
            tick={{ fill: '#91A5BA', fontSize: 11 }}
            tickLine={false}
            unit={` ${unit}`}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: 'rgba(8, 22, 38, 0.95)',
              borderColor: 'rgba(50, 217, 240, 0.35)',
              borderRadius: '10px',
              color: '#F4F8FC',
              fontSize: '12px',
            }}
          />
          {showForecastBand && (
            <Area
              type="monotone"
              dataKey="upper"
              name={`Upper Confidence (${unit})`}
              fill="rgba(67, 124, 255, 0.16)"
              stroke="none"
            />
          )}
          <Bar
            dataKey="observed"
            name={`Observed (${unit})`}
            fill="#32D9F0"
            radius={[4, 4, 0, 0]}
            maxBarSize={24}
          />
          <Line
            type="monotone"
            dataKey="normal"
            name={`Climatology Normal (${unit})`}
            stroke="#20D6A0"
            strokeWidth={2}
            dot={false}
          />
          {showForecastBand && (
            <Line
              type="monotone"
              dataKey="predicted"
              name={`Predicted (${unit})`}
              stroke="#437CFF"
              strokeWidth={2}
              strokeDasharray="4 4"
              dot={false}
            />
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
