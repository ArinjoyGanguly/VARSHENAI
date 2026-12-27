import type { DatasetMetadata, ModelStatusInfo, RainfallCategory } from '@/types/climate';

export const APP_CONFIG = {
  name: import.meta.env.VITE_APP_NAME || 'VARSHAAI',
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  enable3DEarth: import.meta.env.VITE_ENABLE_3D_EARTH !== 'false',
} as const;

export const RAINFALL_CATEGORIES: Array<{
  key: RainfallCategory;
  label: string;
  range: string;
  color: string;
  bgClass: string;
  borderClass: string;
}> = [
  {
    key: 'large_excess',
    label: 'Large Excess',
    range: '+60% and above',
    color: '#32D9F0',
    bgClass: 'bg-[#32D9F0]/20',
    borderClass: 'border-[#32D9F0]/45',
  },
  {
    key: 'excess',
    label: 'Excess',
    range: '+20% to +59%',
    color: '#437CFF',
    bgClass: 'bg-[#437CFF]/20',
    borderClass: 'border-[#437CFF]/45',
  },
  {
    key: 'normal',
    label: 'Normal',
    range: '-19% to +19%',
    color: '#20D6A0',
    bgClass: 'bg-[#20D6A0]/20',
    borderClass: 'border-[#20D6A0]/45',
  },
  {
    key: 'deficient',
    label: 'Deficient',
    range: '-20% to -59%',
    color: '#F59E0B',
    bgClass: 'bg-amber-500/20',
    borderClass: 'border-amber-500/45',
  },
  {
    key: 'large_deficient',
    label: 'Large Deficient',
    range: '-60% to -99%',
    color: '#F43F5E',
    bgClass: 'bg-rose-500/20',
    borderClass: 'border-rose-500/45',
  },
  {
    key: 'no_rain',
    label: 'No Rain',
    range: '-100%',
    color: '#9F1239',
    bgClass: 'bg-rose-900/25',
    borderClass: 'border-rose-800/50',
  },
];

/**
 * Real data source definitions for transparent documentation.
 * Clearly distinguishes available datasets from planned integrations.
 */
export const DATA_SOURCE_REGISTRY: DatasetMetadata[] = [
  {
    id: 'imd-gridded',
    name: 'IMD Gridded Rainfall',
    fullName: 'India Meteorological Department Daily Gridded Rainfall (0.25° × 0.25°)',
    provider: 'India Meteorological Department (IMD), Pune',
    resolution: '0.25° × 0.25° (~25 km)',
    temporalCoverage: '1901 – Present (Daily)',
    status: 'available',
    integrationNote: 'Primary ground-calibrated reference grid for historical baseline & departure analysis.',
    lastSyncedAt: null,
    license: 'IMD Open Research & Academic Use',
  },
  {
    id: 'district-boundaries',
    name: 'India District Boundaries',
    fullName: 'Official Administrative District Shapefiles & GeoJSON Polygons',
    provider: 'Survey of India / Census / DataMeet Open Boundaries',
    resolution: 'District-level vector polygons',
    temporalCoverage: 'Administrative reference geometry',
    status: 'available',
    integrationNote: 'Spatial aggregation layer mapping gridded cells to Indian districts.',
    lastSyncedAt: null,
    license: 'Open Government / CC-BY',
  },
  {
    id: 'chirps',
    name: 'CHIRPS v3.0',
    fullName: 'Climate Hazards Group InfraRed Precipitation with Station data (India Subset)',
    provider: 'UCSB Climate Hazards Center',
    resolution: '0.05° × 0.05° (~5.5 km)',
    temporalCoverage: '2024 – 2025 (Monthly India)',
    status: 'available',
    integrationNote: 'High-resolution satellite + station blend ingested for independent district cross-validation.',
    lastSyncedAt: null,
    license: 'Public Domain / Open Data',
  },
  {
    id: 'era5-land',
    name: 'ERA5-Land Reanalysis',
    fullName: 'ECMWF Copernicus Climate Change Service Land Reanalysis',
    provider: 'ECMWF / Copernicus (C3S)',
    resolution: '0.1° × 0.1° (~9 km)',
    temporalCoverage: '1950 – Present (Hourly / Monthly)',
    status: 'planned',
    integrationNote: 'Planned integration for soil moisture, evapotranspiration, and atmospheric covariates.',
    lastSyncedAt: null,
    license: 'Copernicus C3S License',
  },
];

export const ML_PIPELINE_MODELS: ModelStatusInfo[] = [
  {
    id: 'isolation-forest',
    name: 'Isolation Forest',
    category: 'Anomaly Detection',
    algorithm: 'Unsupervised Tree-Based Isolation',
    description:
      'Flags unusual rainfall spikes, cloudburst-scale excursions, and severe dry spells by measuring how easily an observation separates from historical seasonal norms.',
    status: 'awaiting_backend',
    inputs: ['Daily/Monthly Rainfall', 'Climatological Departure %', 'Rolling 7-Day Cumulative'],
    outputs: ['Anomaly Score (-1 to 1)', 'Severity Tier', 'Outlier Flag'],
    metrics: [
      { label: 'Contamination Parameter', value: null },
      { label: 'Detected Events', value: null },
    ],
  },
  {
    id: 'kmeans',
    name: 'K-Means Clustering',
    category: 'Clustering',
    algorithm: 'Centroid-Based Unsupervised Partitioning',
    description:
      'Groups Indian districts with similar monsoon onset, seasonal volume, and inter-annual variability into coherent climate regimes.',
    status: 'awaiting_backend',
    inputs: ['Monsoon Share %', 'Annual Mean', 'Coefficient of Variation', 'Dry-Spell Index'],
    outputs: ['Climate Cluster ID', 'Regime Centroid Distance'],
    metrics: [
      { label: 'Optimal k (Silhouette)', value: null },
      { label: 'Inertia', value: null },
    ],
  },
  {
    id: 'random-forest',
    name: 'Random Forest',
    category: 'Regression / Forecasting',
    algorithm: 'Bagged Ensemble Decision Trees',
    description:
      'Captures non-linear relationships between lag rainfall, seasonal cycles, and regional predictors to establish interpretable baseline forecasts.',
    status: 'awaiting_backend',
    inputs: ['Lag Rainfall Features', 'Month Sin/Cos Encoding', 'District Spatial Encoding'],
    outputs: ['Predicted Rainfall (mm)', 'Tree Variance Interval'],
    metrics: [
      { label: 'Validation RMSE', value: null },
      { label: 'R² Score', value: null },
    ],
  },
  {
    id: 'xgboost',
    name: 'XGBoost',
    category: 'Regression / Forecasting',
    algorithm: 'Gradient Boosted Decision Trees',
    description:
      'Sequentially corrects residual forecast errors across complex monsoon transitions to generate sharp short- and medium-range rainfall predictions.',
    status: 'awaiting_backend',
    inputs: ['Multi-Horizon Lags', 'Rolling Anomalies', 'Elevation & Coastal Proximity'],
    outputs: ['Point Forecast (mm)', 'Quantile Confidence Bands'],
    metrics: [
      { label: 'Validation MAE', value: null },
      { label: 'Validation RMSE', value: null },
    ],
  },
  {
    id: 'pca',
    name: 'PCA (Principal Component Analysis)',
    category: 'Dimensionality Reduction',
    algorithm: 'Orthogonal Linear Projection',
    description:
      'Compresses decades of multi-month district rainfall records into dominant spatial-temporal modes so clusters and long-term shifts are easy to visualize.',
    status: 'awaiting_backend',
    inputs: ['Standardized Monthly Vectors', 'Multi-Decade Variability Matrix'],
    outputs: ['PC1 / PC2 / PC3 Coordinates', 'Explained Variance Ratio'],
    metrics: [
      { label: 'Cumulative Variance (2D)', value: null },
      { label: 'Components Retained', value: null },
    ],
  },
];

export const INDIA_EARTH_OBSERVATION_POINTS: Array<{
  id: string;
  label: string;
  region: string;
  lat: number;
  lon: number;
  accent: 'cyan' | 'emerald' | 'blue';
}> = [
  { id: 'mumbai', label: 'Konkan Coast', region: 'Western Ghats Belt', lat: 19.076, lon: 72.8777, accent: 'cyan' },
  { id: 'delhi', label: 'Indo-Gangetic Plain', region: 'Northern Basin', lat: 28.6139, lon: 77.209, accent: 'blue' },
  { id: 'bengaluru', label: 'Deccan Plateau', region: 'Southern Interior', lat: 12.9716, lon: 77.5946, accent: 'emerald' },
  { id: 'kolkata', label: 'Gangetic Delta', region: 'Bay of Bengal Rim', lat: 22.5726, lon: 88.3639, accent: 'cyan' },
  { id: 'guwahati', label: 'Brahmaputra Valley', region: 'Northeast Monsoon Zone', lat: 26.1445, lon: 91.7362, accent: 'emerald' },
  { id: 'jaipur', label: 'Arid Northwest', region: 'Thar Transition', lat: 26.9124, lon: 75.7873, accent: 'blue' },
  { id: 'chennai', label: 'Coromandel Coast', region: 'Northeast Monsoon', lat: 13.0827, lon: 80.2707, accent: 'cyan' },
];
