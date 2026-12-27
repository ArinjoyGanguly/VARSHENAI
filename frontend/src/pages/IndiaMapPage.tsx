import { useState } from 'react';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { IndiaHeatmapCanvas } from '@/components/maps/IndiaHeatmapCanvas';
import { useBackendHealth, useIndiaGeoJson, useMapRainfall } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

export function IndiaMapPage() {
  const [metric, setMetric] = useState<'departure' | 'actual' | 'normal'>('departure');
  const { connectionState } = useBackendHealth();
  const { dateRange, setDateRange } = useDashboardPreferences();

  const isConnected = connectionState === 'connected';
  const geoQuery = useIndiaGeoJson(undefined, isConnected);
  const mapQuery = useMapRainfall(dateRange, metric, undefined, isConnected);

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#20D6A0]">
            Geospatial Intelligence
          </span>
          <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
            Interactive India Rainfall Map
          </h1>
        </div>
        <DateRangeSelector value={dateRange} onChange={setDateRange} />
      </div>

      <IndiaHeatmapCanvas
        geoFeatures={geoQuery.data?.features}
        mapDistricts={mapQuery.data?.districts}
        metric={metric}
        onChangeMetric={setMetric}
        dateRange={dateRange}
        backendStatus={connectionState}
        isLoading={isConnected && (geoQuery.isLoading || mapQuery.isLoading)}
        isError={isConnected && (geoQuery.isError || mapQuery.isError)}
        errorMessage={geoQuery.error?.message ?? mapQuery.error?.message}
        onRetry={() => {
          void geoQuery.refetch();
          void mapQuery.refetch();
        }}
      />
    </div>
  );
}
