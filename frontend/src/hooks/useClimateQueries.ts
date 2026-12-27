import { useQuery } from '@tanstack/react-query';
import { climateApi } from '@/services/climateApi';
import type { BackendConnectionState, DateRangeValue } from '@/types/climate';

export const queryKeys = {
  health: ['backend', 'health'] as const,
  overview: (range: DateRangeValue) => ['dashboard', 'overview', range.startDate, range.endDate] as const,
  states: ['states'] as const,
  districts: (q?: string, state?: string) => ['districts', q ?? '', state ?? ''] as const,
  districtDetail: (id: string, range: DateRangeValue) =>
    ['district', id, range.startDate, range.endDate] as const,
  analytics: (range: DateRangeValue, state?: string, agg = 'daily') =>
    ['analytics', range.startDate, range.endDate, state ?? 'all', agg] as const,
  comparison: (range: DateRangeValue, state?: string) =>
    ['comparison', range.startDate, range.endDate, state ?? 'all'] as const,
  indiaGeoJson: (state?: string) => ['geography', 'india', state ?? 'all'] as const,
  mapRainfall: (range: DateRangeValue, metric: string, state?: string) =>
    ['map', 'rainfall', range.startDate, range.endDate, metric, state ?? 'all'] as const,
  anomalies: (range: DateRangeValue, severity?: string) =>
    ['anomalies', range.startDate, range.endDate, severity ?? 'all'] as const,
  predictions: (horizon: number, districtId?: string, modelType = 'xgboost') =>
    ['predictions', horizon, districtId ?? 'all', modelType] as const,
  clusters: ['clusters'] as const,
  modelvarsha: ['models', 'modelvarsha'] as const,
  agriculture: (range: DateRangeValue, districtId?: string) =>
    ['agriculture', range.startDate, range.endDate, districtId ?? 'all'] as const,
  datasets: ['datasets'] as const,
  models: ['models'] as const,
};

export function useBackendHealth() {
  const query = useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => climateApi.getHealth(signal),
    retry: 2,
    retryDelay: 1000,
    staleTime: 60_000,
    refetchInterval: 30_000,
    refetchOnWindowFocus: false,
  });

  const connectionState: BackendConnectionState = query.isLoading
    ? 'checking'
    : query.isSuccess && query.data?.status === 'ok'
      ? 'connected'
      : 'disconnected';

  return {
    ...query,
    connectionState,
  };
}

export function useDashboardOverview(dateRange: DateRangeValue, enabled = true) {
  return useQuery({
    queryKey: queryKeys.overview(dateRange),
    queryFn: ({ signal }) => climateApi.getDashboardOverview(dateRange, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function useStatesQuery(enabled = true) {
  return useQuery({
    queryKey: queryKeys.states,
    queryFn: ({ signal }) => climateApi.getStates(signal),
    enabled,
    retry: false,
    staleTime: 300_000,
  });
}

export function useDistrictSearch(query: string, state?: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.districts(query, state),
    queryFn: ({ signal }) => climateApi.getDistricts(query, state, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function useDistrictDetail(districtId: string, dateRange: DateRangeValue, enabled = true) {
  return useQuery({
    queryKey: queryKeys.districtDetail(districtId, dateRange),
    queryFn: ({ signal }) => climateApi.getDistrictDetail(districtId, dateRange, signal),
    enabled: enabled && Boolean(districtId),
    retry: false,
    staleTime: 60_000,
  });
}

export function useRainfallAnalytics(
  dateRange: DateRangeValue,
  state?: string,
  aggregation: 'daily' | 'monthly' | 'annual' = 'daily',
  enabled = true
) {
  return useQuery({
    queryKey: queryKeys.analytics(dateRange, state, aggregation),
    queryFn: ({ signal }) => climateApi.getRainfallAnalytics(dateRange, state, aggregation, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function useRainfallComparison(dateRange: DateRangeValue, state?: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.comparison(dateRange, state),
    queryFn: ({ signal }) => climateApi.getRainfallComparison(dateRange, state, signal),
    enabled,
    retry: false,
    staleTime: 120_000,
  });
}

export function useIndiaGeoJson(state?: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.indiaGeoJson(state),
    queryFn: ({ signal }) => climateApi.getIndiaGeoJson(state, signal),
    enabled,
    retry: false,
    staleTime: 600_000,
  });
}

export function useMapRainfall(
  dateRange: DateRangeValue,
  metric: 'departure' | 'actual' | 'normal' = 'departure',
  state?: string,
  enabled = true
) {
  return useQuery({
    queryKey: queryKeys.mapRainfall(dateRange, metric, state),
    queryFn: ({ signal }) => climateApi.getMapRainfall(dateRange, metric, state, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function useAnomalies(dateRange: DateRangeValue, severity?: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.anomalies(dateRange, severity),
    queryFn: ({ signal }) => climateApi.getAnomalies(dateRange, severity, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function usePredictions(
  horizonDays: number,
  districtId?: string,
  modelType: 'xgboost' | 'random_forest' = 'xgboost',
  enabled = true
) {
  return useQuery({
    queryKey: queryKeys.predictions(horizonDays, districtId, modelType),
    queryFn: ({ signal }) => climateApi.getPredictions(horizonDays, districtId, modelType, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function useClusters(enabled = true) {
  return useQuery({
    queryKey: queryKeys.clusters,
    queryFn: ({ signal }) => climateApi.getClusters(signal),
    enabled,
    retry: false,
    staleTime: 120_000,
  });
}

export function useModelvarshaDetails(enabled = true) {
  return useQuery({
    queryKey: queryKeys.modelvarsha,
    queryFn: ({ signal }) => climateApi.getModelvarshaDetails(signal),
    enabled,
    retry: false,
    staleTime: 300_000,
  });
}

export function useAgricultureInsights(dateRange: DateRangeValue, districtId?: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.agriculture(dateRange, districtId),
    queryFn: ({ signal }) => climateApi.getAgricultureInsights(dateRange, districtId, signal),
    enabled,
    retry: false,
    staleTime: 60_000,
  });
}

export function useDatasetsQuery(enabled = true) {
  return useQuery({
    queryKey: queryKeys.datasets,
    queryFn: ({ signal }) => climateApi.getDatasets(signal),
    enabled,
    retry: false,
    staleTime: 120_000,
  });
}

export function useModelsQuery(enabled = true) {
  return useQuery({
    queryKey: queryKeys.models,
    queryFn: ({ signal }) => climateApi.getModels(signal),
    enabled,
    retry: false,
    staleTime: 120_000,
  });
}
