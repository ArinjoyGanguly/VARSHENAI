export type BackendConnectionState = 'connected' | 'disconnected' | 'checking';

export type RainfallCategory =
  | 'large_excess'
  | 'excess'
  | 'normal'
  | 'deficient'
  | 'large_deficient'
  | 'no_rain';

export type DatasetAvailabilityStatus = 'available' | 'planned' | 'syncing';

export interface BackendHealthResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  timestamp: string;
  datasetsLoaded: string[];
  modelsReady: string[];
  lastDatasetSync: string | null;
  databaseObservations?: number;
}

export interface DatasetMetadata {
  id: string;
  name: string;
  fullName: string;
  provider: string;
  resolution: string;
  temporalCoverage: string;
  status: DatasetAvailabilityStatus;
  integrationNote: string;
  lastSyncedAt: string | null;
  license: string;
}

export interface DistrictSummary {
  id: string;
  name: string;
  state: string;
  centroid: [number, number]; // [lat, lon]
  area_sq_km?: number | null;
  observedRainfallMm: number | null;
  normalRainfallMm: number | null;
  departurePct: number | null;
  category: RainfallCategory | null;
  anomalyScore: number | null;
  clusterId: number | null;
}

export interface RainfallPeriodMetric {
  actualMm: number | null;
  normalMm: number | null;
  departurePct: number | null;
  category?: string | null;
  source?: string;
}

export interface DistrictPrecipitationSummary {
  latestDate: string | null;
  daily: RainfallPeriodMetric | null;
  weekly: RainfallPeriodMetric | null;
  monthly: RainfallPeriodMetric | null;
  cumulative: RainfallPeriodMetric | null;
  peakDailyMm: number | null;
  peakDailyDate: string | null;
  meanDailyMm: number | null;
  rainyDaysCount: number;
  dryDaysCount: number;
  heavyRainDaysCount: number;
  observationDaysCount: number;
  consecutiveDryDays: number;
  consecutiveWetDays: number;
  rolling14dMm: number | null;
  rolling90dMm: number | null;
  variabilityCv: number | null;
  season: string | null;
}

export interface DistrictRiskScore {
  level: 'Low' | 'Moderate' | 'Elevated' | 'High';
  scorePct: number;
  drivers: string[];
}

export interface DistrictHazardRisk {
  flood: DistrictRiskScore;
  drought: DistrictRiskScore;
  methodologyNote: string;
}

export interface DistrictClusterProfile {
  clusterId: number;
  label: string;
  description: string;
  wetDayFractionPct: number | null;
  p95DailyMm: number | null;
  historicalMaxDryStreak: number | null;
}

export interface DistrictDetailResponse {
  district: DistrictSummary;
  precipitationSummary?: DistrictPrecipitationSummary | null;
  hazardRisk?: DistrictHazardRisk | null;
  clusterProfile?: DistrictClusterProfile | null;
  timeSeries: RainfallTimeSeriesPoint[];
  anomalies: AnomalyEvent[];
  agriculture: AgricultureInsight | null;
}

export interface RainfallTimeSeriesPoint {
  date: string;
  observedMm: number | null;
  normalMm: number | null;
  predictedMm?: number | null;
  lowerBoundMm?: number | null;
  upperBoundMm?: number | null;
}

export interface AnomalyEvent {
  id: string;
  districtId: string;
  districtName: string;
  state: string;
  date: string;
  severity: 'moderate' | 'high' | 'extreme';
  score: number;
  model: string;
  summary: string;
}

export interface PredictionRecord {
  districtId: string;
  districtName: string;
  horizonDays: number;
  model: string;
  predictedRainfallMm?: number;
  uncertaintyLowerMm?: number;
  uncertaintyUpperMm?: number;
  baseObservationDate?: string;
  testRmseMm?: number;
  testR2?: number;
  series: RainfallTimeSeriesPoint[];
  confidenceNote: string;
}

export interface StateRecord {
  id: number;
  code: string;
  name: string;
  district_count: number;
}

export interface MapDistrictMetric {
  district_code: string;
  district_name: string;
  state_name: string;
  centroid: [number, number] | null;
  has_geometry: boolean;
  observed_mm: number | null;
  normal_mm: number | null;
  departure_pct: number | null;
  calculated_category: string | null;
  metric_value: number | null;
  observation_count: number;
}

export interface SourceComparisonRecord {
  source_key: string;
  source_name: string;
  observation_count: number;
  mean_daily_mm: number | null;
  total_mm: number | null;
}

export interface ModelvarshaBundleResponse {
  available: boolean;
  metadata: Record<string, unknown>;
  xgboost_metrics: Record<string, unknown>;
  xgboost_feature_importances: Array<{ feature: string; importance: number }>;
  random_forest_metrics: Record<string, unknown>;
  random_forest_feature_importances: Array<{ feature: string; importance: number }>;
  isolation_forest_metrics: Record<string, unknown>;
  kmeans_metrics: Record<string, unknown>;
  pca: {
    metrics: Record<string, unknown>;
    explained_variance: Array<{
      component: string;
      explained_variance_ratio: number;
      cumulative_variance_ratio: number;
    }>;
    temporal_projections: Array<{
      date: string;
      pc1: number;
      pc2: number;
      pc3: number;
    }>;
  };
}

export interface ClusterGroup {
  clusterId: number;
  label: string;
  description: string;
  districtCount: number;
  meanAnnualRainfallMm: number | null;
  monsoonSharePct: number | null;
  pcaVarianceExplained: number | null;
}

export interface AgricultureInsight {
  districtId: string;
  districtName: string;
  season: 'Kharif' | 'Rabi' | 'Zaid';
  soilMoistureIndex: number | null;
  moistureStressLevel: 'low' | 'moderate' | 'high' | 'unknown';
  sowingWindowStatus: string;
  advisory: string;
}

export interface ModelStatusInfo {
  id: string;
  name: string;
  category: 'Anomaly Detection' | 'Clustering' | 'Regression / Forecasting' | 'Dimensionality Reduction';
  algorithm: string;
  description: string;
  status: 'ready' | 'awaiting_backend' | 'training';
  inputs: string[];
  outputs: string[];
  metrics: Array<{ label: string; value: string | null }>;
}

export interface DashboardOverviewResponse {
  activeDistrictsCount: number;
  monitoredStatesCount: number;
  latestObservationDate: string | null;
  activeAnomaliesCount: number;
  datasetFreshness: string | null;
  regionalSummary: RainfallTimeSeriesPoint[];
  topAnomalies: AnomalyEvent[];
}

export interface DateRangeValue {
  startDate: string;
  endDate: string;
  preset: '7d' | '30d' | 'monsoon' | 'annual' | 'custom';
}

export interface UserPreferences {
  compactDensity: boolean;
  animationsEnabled: boolean;
  enable3DEarth: boolean;
  unit: 'mm' | 'cm';
}
