import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowUpRight,
  CloudRain,
  Droplets,
  Flame,
  Map as MapIcon,
  MapPin,
  Minus,
  Plus,
  RotateCcw,
  Search,
  Waves,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { ErrorState } from '@/components/common/ErrorState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import { RainfallCategoryLegend } from '@/components/common/RainfallCategoryLegend';
import { IndiaOceanBackdrop } from '@/components/maps/IndiaOceanBackdrop';
import { useDistrictDetail } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';
import { APP_CONFIG } from '@/utils/constants';
import type {
  BackendConnectionState,
  DateRangeValue,
  DistrictRiskScore,
  MapDistrictMetric,
} from '@/types/climate';

interface GeeEra5Record {
  date: string;
  precipitation_mm: number | null;
  temperature_c: number | null;
  soil_moisture_m3m3: number | null;
  source: string;
}

interface LiveWeatherSummary {
  temperatureC: number | null;
  humidityPct: number | null;
  currentPrecipMm: number | null;
  past30dPrecipMm: number | null;
  soilMoisture: number | null;
  sourceLabel: string;
}

interface GeoFeature {
  type: string;
  properties: Record<string, unknown>;
  geometry: {
    type: 'Polygon' | 'MultiPolygon';
    coordinates: unknown;
  };
}

interface IndiaHeatmapCanvasProps {
  geoFeatures?: GeoFeature[];
  mapDistricts?: MapDistrictMetric[];
  metric: 'departure' | 'actual' | 'normal';
  onChangeMetric: (m: 'departure' | 'actual' | 'normal') => void;
  dateRange: DateRangeValue;
  backendStatus: BackendConnectionState;
  isLoading: boolean;
  isError?: boolean;
  errorMessage?: string;
  onRetry?: () => void;
}

interface RenderedPolygon {
  key: string;
  code: string;
  shapeName: string;
  stateName: string;
  areaSqKm: number | null;
  centroidSvg: [number, number] | null;
  fill: string;
  pathD: string;
  metricRec?: MapDistrictMetric;
  isStateProxy?: boolean;
}

const CATEGORY_COLORS: Record<string, string> = {
  LE: '#32D9F0',
  E: '#437CFF',
  N: '#20D6A0',
  D: '#F59E0B',
  LD: '#F43F5E',
  NR: '#9F1239',
  ND: '#24344D',
};

const CATEGORY_META: Record<string, { label: string; color: string }> = {
  LE: { label: 'Large Excess', color: '#32D9F0' },
  E: { label: 'Excess', color: '#437CFF' },
  N: { label: 'Normal', color: '#20D6A0' },
  D: { label: 'Deficient', color: '#F59E0B' },
  LD: { label: 'Large Deficient', color: '#F43F5E' },
  NR: { label: 'No Rain', color: '#FB7185' },
  ND: { label: 'Unmatched / No Data', color: '#91A5BA' },
};

const RISK_STYLE: Record<DistrictRiskScore['level'], { text: string; bar: string; bg: string }> = {
  Low: {
    text: 'text-[#20D6A0]',
    bar: 'bg-[#20D6A0]',
    bg: 'border-[#20D6A0]/30 bg-[#20D6A0]/10',
  },
  Moderate: {
    text: 'text-[#F59E0B]',
    bar: 'bg-[#F59E0B]',
    bg: 'border-[#F59E0B]/30 bg-[#F59E0B]/10',
  },
  Elevated: {
    text: 'text-orange-400',
    bar: 'bg-orange-400',
    bg: 'border-orange-400/35 bg-orange-400/10',
  },
  High: {
    text: 'text-[#F43F5E]',
    bar: 'bg-[#F43F5E]',
    bg: 'border-[#F43F5E]/35 bg-[#F43F5E]/10',
  },
};

function normalizeDistrictKey(state: string, name: string): string {
  const s = state.toUpperCase().replace(/[^A-Z0-9]/g, '');
  const n = name.toUpperCase().replace(/[^A-Z0-9]/g, '');
  return `${s}__${n}`;
}

function projectCoord(lon: number, lat: number): [number, number] {
  const x = ((lon - 67.5) / (98.0 - 67.5)) * 440 + 30;
  const y = ((37.5 - lat) / (37.5 - 6.5)) * 460 + 20;
  return [x, y];
}

function ringToPath(ring: number[][]): string {
  if (!ring || ring.length === 0) return '';
  let d = '';
  for (let i = 0; i < ring.length; i++) {
    const [x, y] = projectCoord(ring[i][0], ring[i][1]);
    d += `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
  }
  return `${d}Z`;
}

function geometryToSvgPath(geometry: GeoFeature['geometry']): string {
  if (!geometry) return '';
  if (geometry.type === 'Polygon') {
    const rings = geometry.coordinates as number[][][];
    return rings.map(ringToPath).join(' ');
  }
  if (geometry.type === 'MultiPolygon') {
    const polys = geometry.coordinates as number[][][][];
    return polys.map((poly) => poly.map(ringToPath).join(' ')).join(' ');
  }
  return '';
}

function getIntensityColor(value: number | null, maxVal: number): string {
  if (value === null || Number.isNaN(value)) return '#162338';
  if (value <= 0) return '#1E1B4B';
  const ratio = Math.min(1, value / Math.max(1, maxVal));
  if (ratio < 0.15) return '#1E3A5F';
  if (ratio < 0.35) return '#2563EB';
  if (ratio < 0.55) return '#20D6A0';
  if (ratio < 0.8) return '#32D9F0';
  return '#7DD3FC';
}

export function IndiaHeatmapCanvas({
  geoFeatures,
  mapDistricts,
  metric,
  onChangeMetric,
  dateRange,
  backendStatus,
  isLoading,
  isError = false,
  errorMessage,
  onRetry,
}: IndiaHeatmapCanvasProps) {
  const [zoom, setZoom] = useState(1);
  const [isWheelZooming, setIsWheelZooming] = useState(false);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragOrigin, setDragOrigin] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [dragMoved, setDragMoved] = useState(false);

  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [popupOpen, setPopupOpen] = useState(false);
  const [hoveredPoly, setHoveredPoly] = useState<RenderedPolygon | null>(null);
  const [mapFilter, setMapFilter] = useState('');

  const { preferences } = useDashboardPreferences();
  const unitFactor = preferences.unit === 'cm' ? 0.1 : 1;
  const formatMeasure = (mm: number | null | undefined) =>
    mm !== null && mm !== undefined
      ? `${(mm * unitFactor).toFixed(preferences.unit === 'cm' ? 2 : 1)} ${preferences.unit}`
      : '—';

  const { metricByCode, metricByName, stateProxyMap } = useMemo(() => {
    const byCode = new Map<string, MapDistrictMetric>();
    const byName = new Map<string, MapDistrictMetric>();
    const stateBuckets = new Map<string, MapDistrictMetric[]>();
    mapDistricts?.forEach((d) => {
      byCode.set(d.district_code, d);
      byName.set(normalizeDistrictKey(d.state_name, d.district_name), d);
      const stKey = d.state_name.toUpperCase().replace(/[^A-Z0-9]/g, '');
      const arr = stateBuckets.get(stKey) ?? [];
      arr.push(d);
      stateBuckets.set(stKey, arr);
    });

    const proxyMap = new Map<string, MapDistrictMetric>();
    stateBuckets.forEach((items, stKey) => {
      const obsVals = items.map((i) => i.observed_mm).filter((v): v is number => v !== null);
      const normVals = items.map((i) => i.normal_mm).filter((v): v is number => v !== null);
      if (obsVals.length === 0) return;
      const avgObs = Number((obsVals.reduce((a, b) => a + b, 0) / obsVals.length).toFixed(2));
      const avgNorm =
        normVals.length > 0
          ? Number((normVals.reduce((a, b) => a + b, 0) / normVals.length).toFixed(2))
          : null;
      const dep =
        avgNorm && avgNorm > 0 ? Number((((avgObs - avgNorm) / avgNorm) * 100).toFixed(2)) : null;
      const cat =
        dep === null
          ? 'ND'
          : dep >= 60
            ? 'LE'
            : dep >= 20
              ? 'E'
              : dep >= -19
                ? 'N'
                : dep >= -59
                  ? 'D'
                  : dep >= -99
                    ? 'LD'
                    : 'NR';
      proxyMap.set(stKey, {
        district_code: items[0].district_code,
        district_name: items[0].state_name,
        state_name: items[0].state_name,
        centroid: null,
        has_geometry: true,
        observed_mm: avgObs,
        normal_mm: avgNorm,
        departure_pct: dep,
        calculated_category: cat,
        metric_value: metric === 'actual' ? avgObs : metric === 'normal' ? avgNorm : dep,
        observation_count: items[0].observation_count,
      });
    });

    return { metricByCode: byCode, metricByName: byName, stateProxyMap: proxyMap };
  }, [mapDistricts, metric]);

  const maxIntensityValue = useMemo(() => {
    if (!mapDistricts || mapDistricts.length === 0 || metric === 'departure') return 100;
    const vals = mapDistricts
      .map((d) => (metric === 'actual' ? d.observed_mm : d.normal_mm))
      .filter((v): v is number => v !== null && v > 0)
      .sort((a, b) => a - b);
    if (vals.length === 0) return 100;
    return vals[Math.floor(vals.length * 0.9)] ?? vals[vals.length - 1];
  }, [mapDistricts, metric]);

  const { renderedPolygons, matchedCount } = useMemo(() => {
    if (!geoFeatures) return { renderedPolygons: [] as RenderedPolygon[], matchedCount: 0 };
    let matched = 0;
    const items: RenderedPolygon[] = geoFeatures.map((feat, idx) => {
      const props = feat.properties ?? {};
      const code = props.district_code ? String(props.district_code) : '';
      const shapeName = String(props.shapeName ?? props.district_name_imd ?? `District ${idx}`);
      const stateName = String(
        props.adm1_state_norm ?? props.state_norm ?? props.adm1_state_raw ?? ''
      );
      const cleanName = String(props.adm2_name_clean ?? shapeName);
      const areaSqKm =
        typeof props.area_sq_km === 'number' ? Math.round(props.area_sq_km) : null;
      const centroidLon = typeof props.centroid_lon === 'number' ? props.centroid_lon : null;
      const centroidLat = typeof props.centroid_lat === 'number' ? props.centroid_lat : null;
      const centroidSvg =
        centroidLon !== null && centroidLat !== null ? projectCoord(centroidLon, centroidLat) : null;

      const directRec =
        (code ? metricByCode.get(code) : undefined) ??
        metricByName.get(normalizeDistrictKey(stateName, cleanName));

      const isUnmappedTerritory = shapeName.toUpperCase() === 'DATA NOT AVAILABLE';
      const stNormKey = stateName.toUpperCase().replace(/[^A-Z0-9]/g, '');
      const proxyRec =
        !directRec && !isUnmappedTerritory
          ? stateProxyMap.get(stNormKey) ??
          (stNormKey.includes('JAMMU') || stNormKey.includes('LADAKH')
            ? stateProxyMap.get('LADAKH') ?? stateProxyMap.get('JAMMUKASHMIR')
            : undefined)
          : undefined;

      const metricRec = directRec ?? proxyRec;
      const isStateProxy = !directRec && Boolean(proxyRec);

      if (directRec) matched += 1;

      const cat = metricRec?.calculated_category ?? 'ND';
      const fill = isUnmappedTerritory
        ? '#091224'
        : metric === 'departure'
          ? (CATEGORY_COLORS[cat] ?? '#24344D')
          : metricRec
            ? getIntensityColor(
              metric === 'actual' ? metricRec.observed_mm : metricRec.normal_mm,
              maxIntensityValue
            )
            : '#24344D';

      return {
        key: String(props.shapeID ?? (code || idx)),
        code: code || directRec?.district_code || '',
        shapeName,
        stateName,
        areaSqKm,
        centroidSvg,
        fill,
        pathD: geometryToSvgPath(feat.geometry),
        metricRec,
        isStateProxy,
      };
    });
    return { renderedPolygons: items, matchedCount: matched };
  }, [geoFeatures, metricByCode, metricByName, stateProxyMap, metric, maxIntensityValue]);

  const selectedPoly = useMemo(
    () => renderedPolygons.find((p) => p.key === selectedKey) ?? null,
    [renderedPolygons, selectedKey]
  );

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setPopupOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const isConnected = backendStatus === 'connected';
  const activeDistrictCode = selectedPoly?.code || selectedPoly?.metricRec?.district_code || '';
  const districtDetailQuery = useDistrictDetail(
    activeDistrictCode,
    dateRange,
    isConnected && Boolean(selectedPoly) && Boolean(activeDistrictCode)
  );
  const detail = districtDetailQuery.data;
  const precip = detail?.precipitationSummary;
  const hazard = detail?.hazardRisk;

  const [liveWeather, setLiveWeather] = useState<LiveWeatherSummary | null>(null);
  const [geeLoading, setGeeLoading] = useState(false);

  const selectedLat =
    detail?.district?.centroid?.[0] ?? selectedPoly?.metricRec?.centroid?.[0] ?? null;
  const selectedLon =
    detail?.district?.centroid?.[1] ?? selectedPoly?.metricRec?.centroid?.[1] ?? null;

  useEffect(() => {
    if (!activeDistrictCode && (selectedLat === null || selectedLon === null)) {
      setLiveWeather(null);
      return;
    }
    const controller = new AbortController();
    setGeeLoading(true);

    const geePromise = activeDistrictCode
      ? fetch(
        `${APP_CONFIG.apiBaseUrl}/gee/district/${encodeURIComponent(activeDistrictCode)}?start_date=2026-12-01&end_date=2026-12-03`,
        { signal: controller.signal }
      )
        .then((res) => (res.ok ? res.json() : null))
        .then((payload) => (Array.isArray(payload?.records) ? (payload.records as GeeEra5Record[]) : null))
        .catch(() => null)
      : Promise.resolve(null);

    const openMeteoPromise =
      selectedLat !== null && selectedLon !== null
        ? fetch(
          `https://api.open-meteo.com/v1/forecast?latitude=${selectedLat}&longitude=${selectedLon}&current=temperature_2m,relative_humidity_2m,precipitation&daily=precipitation_sum&past_days=30&forecast_days=1&timezone=Asia%2FKolkata`,
          { signal: controller.signal }
        )
          .then((res) => (res.ok ? res.json() : null))
          .catch(() => null)
        : Promise.resolve(null);

    Promise.all([geePromise, openMeteoPromise])
      .then(([gee, meteo]) => {
        if (controller.signal.aborted) return;
        const latestG = gee && gee.length > 0 ? gee[gee.length - 1] : null;
        const dailySums: Array<number | null> = Array.isArray(meteo?.daily?.precipitation_sum)
          ? meteo.daily.precipitation_sum
          : [];
        const past30d =
          dailySums.length > 0
            ? Number(
              dailySums
                .reduce((acc: number, v) => acc + (typeof v === 'number' ? v : 0), 0)
                .toFixed(1)
            )
            : null;
        if (meteo?.current || latestG) {
          setLiveWeather({
            temperatureC:
              typeof meteo?.current?.temperature_2m === 'number'
                ? Number(meteo.current.temperature_2m.toFixed(1))
                : latestG?.temperature_c ?? null,
            humidityPct:
              typeof meteo?.current?.relative_humidity_2m === 'number'
                ? Math.round(meteo.current.relative_humidity_2m)
                : null,
            currentPrecipMm:
              typeof meteo?.current?.precipitation === 'number'
                ? Number(meteo.current.precipitation.toFixed(1))
                : latestG?.precipitation_mm ?? null,
            past30dPrecipMm: past30d,
            soilMoisture: latestG?.soil_moisture_m3m3 ?? null,
            sourceLabel: latestG ? 'GEE ERA5-Land + Open-Meteo' : 'Open-Meteo Live API',
          });
        } else {
          setLiveWeather(null);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setGeeLoading(false);
      });

    return () => controller.abort();
  }, [activeDistrictCode, selectedLat, selectedLon]);

  const searchMatches = useMemo(() => {
    const q = mapFilter.trim().toLowerCase();
    if (!q || renderedPolygons.length === 0) return [];
    return renderedPolygons
      .filter(
        (p) =>
          p.shapeName.toLowerCase().includes(q) ||
          p.stateName.toLowerCase().includes(q) ||
          p.code.toLowerCase().includes(q)
      )
      .slice(0, 8);
  }, [mapFilter, renderedPolygons]);

  const topActiveDistricts = useMemo(() => {
    if (!mapDistricts || mapDistricts.length === 0) return [];
    return [...mapDistricts]
      .filter((d) => d.metric_value !== null)
      .sort((a, b) => (b.metric_value ?? -999) - (a.metric_value ?? -999))
      .slice(0, 5);
  }, [mapDistricts]);

  const handleSelectPolygon = (poly: RenderedPolygon) => {
    setSelectedKey(poly.key);
    setPopupOpen(true);
  };

  const popupPositionStyle = useMemo(() => {
    if (!selectedPoly?.centroidSvg) {
      return { right: '16px', bottom: '16px' } as const;
    }
    const [cx, cy] = selectedPoly.centroidSvg;
    const placeLeft = cx > 265;
    const placeTop = cy > 275;
    return {
      left: placeLeft ? '16px' : undefined,
      right: !placeLeft ? '16px' : undefined,
      top: placeTop ? '16px' : undefined,
      bottom: !placeTop ? '16px' : undefined,
    } as const;
  }, [selectedPoly]);

  const selectedCatCode = selectedPoly?.metricRec?.calculated_category ?? 'ND';
  const selectedCatMeta = CATEGORY_META[selectedCatCode] ?? CATEGORY_META.ND;

  return (
    <div className="space-y-4">
      <div className="glass-surface rounded-2xl p-4 sm:p-6">
        {/* Header & Controls */}
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-3 pb-4 border-b border-white/[0.07]">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#32D9F0]/30 bg-[#32D9F0]/10 text-[#32D9F0]">
              <MapIcon className="h-4.5 w-4.5" />
            </div>
            <div>
              <h3 className="font-[var(--font-display)] text-base font-semibold text-[#F4F8FC]">
                India District Rainfall Map
              </h3>
              <p className="text-xs text-[#91A5BA]">
                {renderedPolygons.length > 0
                  ? `${matchedCount} districts monitored · Click any district to inspect`
                  : 'Loading district map'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Quick District / State Search on Map */}
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#91A5BA]" />
              <input
                type="text"
                value={mapFilter}
                onChange={(e) => setMapFilter(e.target.value)}
                placeholder="Find district or state..."
                aria-label="Find district on map"
                className="w-48 sm:w-56 rounded-lg border border-white/10 bg-[#050914] pl-8 pr-7 py-1.5 text-xs text-[#F4F8FC] placeholder:text-[#91A5BA]/60 focus:border-[#32D9F0]/50 focus:outline-none"
              />
              {mapFilter && (
                <button
                  type="button"
                  onClick={() => setMapFilter('')}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
                  aria-label="Clear map search"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}

              {searchMatches.length > 0 && (
                <div className="absolute left-0 top-full mt-1.5 z-40 w-72 rounded-xl border border-white/15 bg-[#081626]/95 p-1.5 shadow-2xl backdrop-blur-xl">
                  {searchMatches.map((m) => (
                    <button
                      key={m.key}
                      type="button"
                      onClick={() => {
                        handleSelectPolygon(m);
                        setMapFilter('');
                      }}
                      className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-[#32D9F0]/12 cursor-pointer"
                    >
                      <div>
                        <div className="font-medium text-[#F4F8FC]">{m.shapeName}</div>
                        <div className="text-[10px] text-[#91A5BA]">{m.stateName}</div>
                      </div>
                      <span
                        className="font-mono text-[11px]"
                        style={{
                          color: (CATEGORY_META[m.metricRec?.calculated_category ?? 'ND'] ?? CATEGORY_META.ND).color,
                        }}
                      >
                        {m.metricRec?.departure_pct !== null && m.metricRec?.departure_pct !== undefined
                          ? `${m.metricRec.departure_pct > 0 ? '+' : ''}${m.metricRec.departure_pct}%`
                          : 'Info'}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="inline-flex rounded-lg border border-white/10 bg-[#050914] p-1 text-xs">
              {(
                [
                  { id: 'departure', label: 'Departure %' },
                  { id: 'actual', label: 'Observed' },
                  { id: 'normal', label: 'Normal' },
                ] as const
              ).map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => onChangeMetric(m.id)}
                  className={`rounded-md px-2.5 py-1 transition-colors cursor-pointer ${metric === m.id
                    ? 'bg-[#32D9F0]/15 text-[#32D9F0]'
                    : 'text-[#91A5BA] hover:text-[#F4F8FC]'
                    }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            <div className="inline-flex items-center gap-1">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(3, Number((z + 0.25).toFixed(2))))}
                className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
                aria-label="Zoom in map"
              >
                <ZoomIn className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.85, Number((z - 0.25).toFixed(2))))}
                className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
                aria-label="Zoom out map"
              >
                <ZoomOut className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => {
                  setZoom(1);
                  setPan({ x: 0, y: 0 });
                }}
                className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
                aria-label="Reset zoom and pan"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        {isError && (
          <div className="mt-4">
            <ErrorState
              title="Rainfall Map Data Error"
              message={errorMessage ?? 'Failed to load district boundaries or rainfall overlay.'}
              onRetry={onRetry}
            />
          </div>
        )}

        <div className="relative mt-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
          {/* Interactive SVG Map Viewport */}
          <div
            className="lg:col-span-8 relative min-h-[480px] sm:min-h-[580px] overflow-hidden rounded-xl border border-[#32D9F0]/25 bg-[#030A18] shadow-[inset_0_1px_0_rgba(255,255,255,0.08),0_0_50px_rgba(50,217,240,0.09)] flex items-center justify-center select-none"
            onWheel={(e) => {
              e.preventDefault();
              setIsWheelZooming(true);
              window.clearTimeout((window as unknown as { __mapZoomTimer?: number }).__mapZoomTimer);
              (window as unknown as { __mapZoomTimer?: number }).__mapZoomTimer = window.setTimeout(
                () => setIsWheelZooming(false),
                180
              );
              const rect = e.currentTarget.getBoundingClientRect();
              const cx = e.clientX - rect.left - rect.width / 2;
              const cy = e.clientY - rect.top - rect.height / 2;
              const factor = e.deltaY < 0 ? 1.18 : 1 / 1.18;
              setZoom((prevZoom) => {
                const nextZoom = Math.min(4, Math.max(0.85, Number((prevZoom * factor).toFixed(3))));
                const ratio = nextZoom / prevZoom;
                setPan((prevPan) => ({
                  x: cx - (cx - prevPan.x) * ratio,
                  y: cy - (cy - prevPan.y) * ratio,
                }));
                return nextZoom;
              });
            }}
            onMouseDown={(e) => {
              if (e.button !== 0) return;
              setIsDragging(true);
              setDragMoved(false);
              setDragOrigin({ x: e.clientX - pan.x, y: e.clientY - pan.y });
            }}
            onMouseMove={(e) => {
              if (!isDragging) return;
              const dx = e.clientX - dragOrigin.x - pan.x;
              const dy = e.clientY - dragOrigin.y - pan.y;
              if (Math.abs(dx) > 3 || Math.abs(dy) > 3) setDragMoved(true);
              setPan({ x: e.clientX - dragOrigin.x, y: e.clientY - dragOrigin.y });
            }}
            onMouseUp={() => setIsDragging(false)}
            onMouseLeave={() => setIsDragging(false)}
          >
            <IndiaOceanBackdrop />
            <div
              className="pointer-events-none absolute inset-0 atmos-grid opacity-20"
              aria-hidden="true"
            />
            {isLoading && renderedPolygons.length === 0 ? (
              <div className="w-2/3">
                <LoadingSkeleton lines={6} heightClass="h-8" />
              </div>
            ) : backendStatus !== 'connected' ? (
              <div className="text-xs text-[#91A5BA] p-6 text-center">
                Connect backend API to display district polygons and rainfall shading.
              </div>
            ) : (
              <svg
                viewBox="0 0 500 500"
                className={`relative z-10 h-full w-full max-h-[580px] ${isDragging ? 'cursor-grabbing' : 'cursor-grab'}`}
                style={{
                  transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                  transition: isDragging
                    ? 'none'
                    : isWheelZooming
                      ? 'transform 90ms linear'
                      : 'transform 360ms cubic-bezier(0.16, 1, 0.3, 1)',
                  willChange: 'transform',
                }}
                role="img"
                aria-label="Interactive India district rainfall map"
              >
                <defs>
                  {/* Coastal 3D elevation + subtle cyan shoreline halo */}
                  <filter id="india-coastal-depth" x="-12%" y="-12%" width="124%" height="124%">
                    <feDropShadow dx="0" dy="8" stdDeviation="8" floodColor="#020814" floodOpacity="0.9" />
                    <feDropShadow dx="0" dy="0" stdDeviation="2.5" floodColor="#32D9F0" floodOpacity="0.18" />
                  </filter>

                  {/* Tactile terrain grain, S-curve tonal contrast, shadows & crisp highlights */}
                  <filter id="india-terrain-fx" x="-5%" y="-5%" width="110%" height="110%">
                    <feColorMatrix type="saturate" values="1.28" in="SourceGraphic" result="satBase" />
                    {/* S-curve tonal contrast: deeper shadows, rich midtones, clean highlights */}
                    <feComponentTransfer in="satBase" result="tonedBase">
                      <feFuncR type="table" tableValues="0 0.04 0.16 0.38 0.68 0.91 1" />
                      <feFuncG type="table" tableValues="0 0.04 0.16 0.38 0.68 0.91 1" />
                      <feFuncB type="table" tableValues="0 0.04 0.17 0.40 0.70 0.93 1" />
                    </feComponentTransfer>
                    <feTurbulence
                      type="fractalNoise"
                      baseFrequency="0.75"
                      numOctaves="2"
                      seed="7"
                      result="noise"
                    />
                    <feColorMatrix
                      type="matrix"
                      values="0 0 0 0 0.9  0 0 0 0 0.95  0 0 0 0 1  0 0 0 0.10 0"
                      in="noise"
                      result="softGrain"
                    />
                    <feComposite in="softGrain" in2="SourceAlpha" operator="in" result="clippedGrain" />
                    <feBlend in="tonedBase" in2="clippedGrain" mode="overlay" result="textured" />

                    {/* Crisp directional specular highlights without washing out shadows */}
                    <feSpecularLighting
                      in="SourceAlpha"
                      surfaceScale="1.6"
                      specularConstant="0.28"
                      specularExponent="20"
                      lightingColor="#BAE6FD"
                      result="specMap"
                    >
                      <feDistantLight azimuth="225" elevation="48" />
                    </feSpecularLighting>
                    <feColorMatrix
                      type="matrix"
                      values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 0.28 0"
                      in="specMap"
                      result="softSpec"
                    />
                    <feComposite in="softSpec" in2="SourceAlpha" operator="in" result="clippedSpec" />
                    <feBlend in="textured" in2="clippedSpec" mode="screen" />
                  </filter>
                </defs>

                <g filter="url(#india-coastal-depth)">
                  <g filter="url(#india-terrain-fx)">
                    {renderedPolygons.map((poly) => {
                      const isSelected = selectedKey === poly.key;
                      const matchesSearch =
                        mapFilter.trim().length > 1 &&
                        (poly.shapeName.toLowerCase().includes(mapFilter.trim().toLowerCase()) ||
                          poly.stateName.toLowerCase().includes(mapFilter.trim().toLowerCase()));
                      return (
                        <path
                          key={poly.key}
                          d={poly.pathD}
                          fill={poly.fill}
                          fillOpacity={isSelected ? 1 : matchesSearch ? 0.98 : 0.96}
                          stroke={
                            isSelected
                              ? '#FFFFFF'
                              : matchesSearch
                                ? '#32D9F0'
                                : 'rgba(4, 14, 30, 0.72)'
                          }
                          strokeLinejoin="round"
                          strokeWidth={isSelected ? 1.6 / zoom : matchesSearch ? 1.2 / zoom : 0.42}
                          className="cursor-pointer transition-opacity hover:opacity-100"
                          onMouseEnter={() => setHoveredPoly(poly)}
                          onMouseLeave={() => setHoveredPoly(null)}
                          onClick={(e) => {
                            e.stopPropagation();
                            if (!dragMoved) handleSelectPolygon(poly);
                          }}
                        />
                      );
                    })}
                  </g>
                </g>

                {/* Render selected district outline on top of all neighbors so every edge is crisp */}
                {selectedPoly && (
                  <g className="pointer-events-none">
                    <path
                      d={selectedPoly.pathD}
                      fill="none"
                      stroke="#32D9F0"
                      strokeOpacity={0.65}
                      strokeWidth={4.2 / zoom}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                    />
                    <path
                      d={selectedPoly.pathD}
                      fill="none"
                      stroke="#FFFFFF"
                      strokeOpacity={0.98}
                      strokeWidth={1.7 / zoom}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                    />
                  </g>
                )}
              </svg>
            )}

            {/* Floating + / - / Reset Map Zoom Controls */}
            <div
              className="absolute bottom-3 right-3 z-20 flex flex-col items-center gap-1 rounded-xl border border-white/15 bg-[#050914]/85 p-1.5 backdrop-blur-xl shadow-lg"
              onMouseDown={(e) => e.stopPropagation()}
              onWheel={(e) => e.stopPropagation()}
            >
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(4, Number((z * 1.3).toFixed(2))))}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[#F4F8FC] hover:bg-[#32D9F0]/20 hover:text-[#32D9F0] transition-colors cursor-pointer"
                title="Zoom in"
                aria-label="Zoom in map"
              >
                <Plus className="h-4 w-4" />
              </button>
              <span className="font-mono text-[10px] text-[#91A5BA] select-none py-0.5">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.85, Number((z / 1.3).toFixed(2))))}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[#F4F8FC] hover:bg-[#32D9F0]/20 hover:text-[#32D9F0] transition-colors cursor-pointer"
                title="Zoom out"
                aria-label="Zoom out map"
              >
                <Minus className="h-4 w-4" />
              </button>
              <div className="h-px w-5 bg-white/10 my-0.5" />
              <button
                type="button"
                onClick={() => {
                  setZoom(1);
                  setPan({ x: 0, y: 0 });
                }}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[#91A5BA] hover:bg-white/10 hover:text-[#F4F8FC] transition-colors cursor-pointer"
                title="Reset view"
                aria-label="Reset zoom and pan"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            </div>

            {/* Hover Tooltip */}
            {hoveredPoly && (
              <div className="pointer-events-none absolute left-3 top-3 z-20 rounded-xl border border-white/15 bg-[#050914]/92 px-3 py-2 text-xs text-[#F4F8FC] shadow-lg backdrop-blur-md">
                <div className="font-semibold">{hoveredPoly.shapeName}</div>
                <div className="text-[11px] text-[#91A5BA] flex items-center gap-2">
                  <span>{hoveredPoly.stateName || 'India'}</span>
                  {hoveredPoly.metricRec && (
                    <span className="font-mono text-[#32D9F0]">
                      · {formatMeasure(hoveredPoly.metricRec.observed_mm)} (
                      {hoveredPoly.metricRec.departure_pct !== null
                        ? `${hoveredPoly.metricRec.departure_pct > 0 ? '+' : ''}${hoveredPoly.metricRec.departure_pct}%`
                        : '—'}
                      )
                    </span>
                  )}
                </div>
              </div>
            )}

            {/* Floating Rich District Popup */}
            {popupOpen && selectedPoly && (
              <div
                style={popupPositionStyle}
                onMouseDown={(e) => e.stopPropagation()}
                onClick={(e) => e.stopPropagation()}
                onWheel={(e) => e.stopPropagation()}
                role="dialog"
                aria-label={`${selectedPoly.shapeName} rainfall popup`}
                className="absolute z-30 w-[calc(100%-2rem)] sm:w-[390px] max-h-[calc(100%-2rem)] overflow-y-auto rounded-2xl border border-[#32D9F0]/35 bg-[#071324]/96 p-4 shadow-[0_24px_60px_rgba(0,0,0,0.85)] backdrop-blur-xl space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-wider text-[#32D9F0]">
                      <MapPin className="h-3 w-3 shrink-0" />
                      <span className="truncate">{selectedPoly.stateName || 'India'}</span>
                      {precip?.season && (
                        <span className="text-[#91A5BA]">· {precip.season}</span>
                      )}
                    </div>
                    <h4 className="mt-0.5 font-[var(--font-display)] text-lg font-semibold text-[#F4F8FC] truncate">
                      {selectedPoly.isStateProxy ? selectedPoly.shapeName : (selectedPoly.metricRec?.district_name ?? selectedPoly.shapeName)}
                    </h4>
                  </div>

                  <button
                    type="button"
                    onClick={() => setPopupOpen(false)}
                    className="rounded-lg border border-white/10 bg-white/5 p-1 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
                    aria-label="Close district popup"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>

                {selectedPoly.isStateProxy && (
                  <div className="rounded-lg border border-[#437CFF]/30 bg-[#437CFF]/10 px-2.5 py-1.5 text-[11px] text-[#F4F8FC]">
                    2021 boundary split — shaded using <strong className="text-[#32D9F0]">{selectedPoly.stateName}</strong> regional mean (no standalone IMD row).
                  </div>
                )}

                {/* Category & Observation Count */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span
                    className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium"
                    style={{
                      borderColor: `${selectedCatMeta.color}44`,
                      backgroundColor: `${selectedCatMeta.color}18`,
                      color: selectedCatMeta.color,
                    }}
                  >
                    <span
                      className="h-1.5 w-1.5 rounded-full"
                      style={{ backgroundColor: selectedCatMeta.color }}
                    />
                    {selectedCatMeta.label}
                  </span>
                  <span className="font-mono text-[11px] text-[#91A5BA]">
                    {precip?.latestDate
                      ? `Latest: ${precip.latestDate}`
                      : selectedPoly.metricRec
                        ? `${selectedPoly.metricRec.observation_count} daily obs`
                        : selectedPoly.areaSqKm
                          ? `${selectedPoly.areaSqKm} km²`
                          : 'ADM2 Polygon'}
                  </span>
                </div>

                {districtDetailQuery.isError && !selectedPoly.isStateProxy && (
                  <div className="rounded-lg border border-[#F43F5E]/30 bg-[#F43F5E]/10 p-2.5 text-[11px] text-[#F4F8FC] flex items-center justify-between gap-2">
                    <span>Failed to load daily breakdown: {districtDetailQuery.error.message}</span>
                    <button
                      type="button"
                      onClick={() => void districtDetailQuery.refetch()}
                      className="rounded border border-white/15 px-2 py-0.5 text-[10px] hover:bg-white/10 cursor-pointer shrink-0"
                    >
                      Retry
                    </button>
                  </div>
                )}

                {/* Period Total & Peak / Rainy Days Breakdown */}
                {selectedPoly.metricRec ? (
                  <>
                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div className="rounded-lg border border-white/10 bg-white/[0.03] p-2.5">
                        <div className="flex items-center justify-between text-[10px] text-[#91A5BA]">
                          <span>Period Total</span>
                          {selectedPoly.metricRec.departure_pct !== null && (
                            <span className="font-mono text-[#32D9F0]">
                              {selectedPoly.metricRec.departure_pct > 0 ? '+' : ''}
                              {selectedPoly.metricRec.departure_pct}%
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 font-mono font-semibold text-[#F4F8FC]">
                          {formatMeasure(selectedPoly.metricRec.observed_mm)}
                        </div>
                        <div className="text-[10px] font-mono text-[#91A5BA]">
                          Norm: {formatMeasure(selectedPoly.metricRec.normal_mm)}
                        </div>
                      </div>

                      <div className="rounded-lg border border-white/10 bg-white/[0.03] p-2.5">
                        <div className="flex items-center justify-between text-[10px] text-[#91A5BA]">
                          <span>Peak Single-Day</span>
                        </div>
                        <div className="mt-0.5 font-mono font-semibold text-[#20D6A0]">
                          {formatMeasure(precip?.peakDailyMm)}
                        </div>
                        <div className="text-[10px] font-mono text-[#91A5BA]">
                          {precip?.peakDailyDate ?? 'Observed peak'}
                        </div>
                      </div>
                    </div>

                    {/* Compact Flood & Drought Summary */}
                    {hazard ? (
                      <div className="grid grid-cols-2 gap-2 text-xs">
                        <div className={`rounded-lg border p-2 ${RISK_STYLE[hazard.flood.level].bg}`}>
                          <div className="flex items-center gap-1 text-[10px] text-[#91A5BA]">
                            <Waves className="h-3 w-3 text-[#32D9F0]" />
                            Flood Risk
                          </div>
                          <div className={`mt-0.5 font-mono font-semibold ${RISK_STYLE[hazard.flood.level].text}`}>
                            {hazard.flood.level} ({hazard.flood.scorePct}%)
                          </div>
                        </div>
                        <div className={`rounded-lg border p-2 ${RISK_STYLE[hazard.drought.level].bg}`}>
                          <div className="flex items-center gap-1 text-[10px] text-[#91A5BA]">
                            <Flame className="h-3 w-3 text-[#F59E0B]" />
                            Drought Risk
                          </div>
                          <div className={`mt-0.5 font-mono font-semibold ${RISK_STYLE[hazard.drought.level].text}`}>
                            {hazard.drought.level} ({hazard.drought.scorePct}%)
                          </div>
                        </div>
                      </div>
                    ) : (
                      districtDetailQuery.isLoading && (
                        <LoadingSkeleton lines={2} heightClass="h-8" />
                      )
                    )}
                  </>
                ) : (
                  <div className="rounded-lg border border-[#F59E0B]/25 bg-[#F59E0B]/10 p-2.5 text-[11px] text-[#F4F8FC] flex items-start gap-2">
                    <AlertCircle className="h-4 w-4 text-[#F59E0B] shrink-0 mt-0.5" />
                    <span>No observation series available for this polygon in the selected window.</span>
                  </div>
                )}

                {selectedPoly.code && (
                  <Link
                    to={`/district/${encodeURIComponent(selectedPoly.code)}`}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#32D9F0] to-[#437CFF] px-3 py-2 text-xs font-semibold text-[#050914] hover:brightness-110 transition-all"
                  >
                    Open Full District Dossier
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                )}
              </div>
            )}
          </div>

          {/* Right Inspection Panel */}
          <div className="lg:col-span-4 rounded-xl border border-white/[0.08] bg-[#050914]/70 p-5 flex flex-col justify-between gap-4">
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-mono uppercase tracking-wider text-[#91A5BA]">
                  District Inspector
                </span>
                {selectedPoly && !popupOpen && (
                  <button
                    type="button"
                    onClick={() => setPopupOpen(true)}
                    className="text-[11px] font-mono text-[#32D9F0] hover:underline cursor-pointer"
                  >
                    Reopen Popup
                  </button>
                )}
              </div>

              {selectedPoly ? (
                <div className="space-y-4">
                  <div>
                    <h4 className="font-[var(--font-display)] text-xl font-semibold text-[#F4F8FC]">
                      {selectedPoly.metricRec?.district_name ?? selectedPoly.shapeName}
                    </h4>
                    <p className="text-xs text-[#91A5BA]">
                      {selectedPoly.stateName}
                      {selectedPoly.areaSqKm ? ` · ${selectedPoly.areaSqKm} km²` : ''}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
                      <div className="text-[#91A5BA] flex items-center gap-1">
                        <CloudRain className="h-3 w-3 text-[#32D9F0]" />
                        Observed Total ({preferences.unit})
                      </div>
                      <div className="mt-1 font-mono text-sm font-semibold text-[#F4F8FC]">
                        {formatMeasure(selectedPoly.metricRec?.observed_mm)}
                      </div>
                      <div className="text-[10px] text-[#91A5BA] mt-0.5">
                        Cumulative rainfall in window
                      </div>
                    </div>
                    <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
                      <div className="text-[#91A5BA] flex items-center gap-1">
                        <Droplets className="h-3 w-3 text-[#20D6A0]" />
                        IMD Normal ({preferences.unit})
                      </div>
                      <div className="mt-1 font-mono text-sm font-semibold text-[#20D6A0]">
                        {formatMeasure(selectedPoly.metricRec?.normal_mm)}
                      </div>
                      <div className="text-[10px] text-[#91A5BA] mt-0.5">
                        Long-period climatology avg
                      </div>
                    </div>
                    <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
                      <div className="text-[#91A5BA]">Rainy Days (≥ 2.5 mm)</div>
                      <div className="mt-1 font-mono text-sm font-semibold text-[#32D9F0]">
                        {precip ? `${precip.rainyDaysCount} / ${precip.observationDaysCount} days` : '—'}
                      </div>
                      <div className="text-[10px] text-[#91A5BA] mt-0.5">
                        IMD rainy-day threshold count
                      </div>
                    </div>
                    <div className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
                      <div className="text-[#91A5BA]">Departure (%)</div>
                      <div className="mt-1 font-mono text-sm font-semibold text-[#F4F8FC]">
                        {selectedPoly.metricRec?.departure_pct !== null &&
                          selectedPoly.metricRec?.departure_pct !== undefined
                          ? `${selectedPoly.metricRec.departure_pct > 0 ? '+' : ''}${selectedPoly.metricRec.departure_pct}%`
                          : '—'}
                      </div>
                      <div className="text-[10px] text-[#91A5BA] mt-0.5">
                        Deviation from IMD normal
                      </div>
                    </div>
                  </div>

                  {hazard && (
                    <div className="grid grid-cols-2 gap-2.5 text-xs">
                      <div
                        className={`rounded-lg border p-2.5 ${RISK_STYLE[hazard.flood.level].bg}`}
                      >
                        <div className="text-[10px] text-[#91A5BA]">Flood Chance</div>
                        <div
                          className={`mt-0.5 font-mono font-semibold ${RISK_STYLE[hazard.flood.level].text}`}
                        >
                          {hazard.flood.level} ({hazard.flood.scorePct}%)
                        </div>
                      </div>
                      <div
                        className={`rounded-lg border p-2.5 ${RISK_STYLE[hazard.drought.level].bg}`}
                      >
                        <div className="text-[10px] text-[#91A5BA]">Drought Chance</div>
                        <div
                          className={`mt-0.5 font-mono font-semibold ${RISK_STYLE[hazard.drought.level].text}`}
                        >
                          {hazard.drought.level} ({hazard.drought.scorePct}%)
                        </div>
                      </div>
                    </div>
                  )}

                  {precip && (
                    <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3 text-[11px] text-[#91A5BA] space-y-1 font-mono">
                      <div className="flex justify-between">
                        <span>Peak Single-Day:</span>
                        <span className="text-[#F4F8FC]">
                          {formatMeasure(precip.peakDailyMm)} ({precip.peakDailyDate ?? '—'})
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span>Consecutive Wet / Dry:</span>
                        <span className="text-[#F4F8FC]">
                          {precip.consecutiveWetDays}d wet · {precip.consecutiveDryDays}d dry
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span>Heavy Rain Days (&gt;=64.5mm):</span>
                        <span className="text-[#32D9F0]">{precip.heavyRainDaysCount}</span>
                      </div>
                    </div>
                  )}

                  {liveWeather ? (
                    <div className="rounded-lg border border-[#32D9F0]/25 bg-[#32D9F0]/[0.06] p-3 space-y-1.5 text-[11px] font-mono">
                      <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[#32D9F0]">
                        <span>Live Climate Feed</span>
                        <span className="text-[#91A5BA] normal-case">{liveWeather.sourceLabel}</span>
                      </div>
                      <div className="grid grid-cols-3 gap-2 pt-1">
                        <div>
                          <div className="text-[10px] text-[#91A5BA]">2m Air Temp</div>
                          <div className="text-[#F4F8FC] font-semibold">
                            {liveWeather.temperatureC !== null ? `${liveWeather.temperatureC} °C` : '—'}
                          </div>
                          <div className="text-[9px] text-[#91A5BA]/80">Surface temp</div>
                        </div>
                        <div>
                          <div className="text-[10px] text-[#91A5BA]">30-Day Rain</div>
                          <div className="text-[#32D9F0] font-semibold">
                            {liveWeather.past30dPrecipMm !== null
                              ? formatMeasure(liveWeather.past30dPrecipMm)
                              : '—'}
                          </div>
                          <div className="text-[9px] text-[#91A5BA]/80">Past 30d total</div>
                        </div>
                        <div>
                          <div className="text-[10px] text-[#91A5BA]">
                            {liveWeather.soilMoisture !== null ? 'Soil Moisture' : 'Rel. Humidity'}
                          </div>
                          <div className="text-[#20D6A0] font-semibold">
                            {liveWeather.soilMoisture !== null
                              ? `${liveWeather.soilMoisture} m³/m³`
                              : liveWeather.humidityPct !== null
                                ? `${liveWeather.humidityPct} %`
                                : '—'}
                          </div>
                          <div className="text-[9px] text-[#91A5BA]/80">
                            {liveWeather.soilMoisture !== null ? 'Volumetric 0–7cm' : 'Air moisture'}
                          </div>
                        </div>
                      </div>
                    </div>
                  ) : (
                    geeLoading && <LoadingSkeleton lines={1} heightClass="h-12" />
                  )}

                  {selectedPoly.code && (
                    <Link
                      to={`/district/${encodeURIComponent(selectedPoly.code)}`}
                      className="inline-flex w-full items-center justify-center rounded-lg bg-[#32D9F0]/15 border border-[#32D9F0]/40 px-3 py-2.5 text-xs font-medium text-[#F4F8FC] hover:bg-[#32D9F0]/25 transition-colors"
                    >
                      Open Full District Dossier
                    </Link>
                  )}
                </div>
              ) : (
                <div className="space-y-4">
                  <p className="text-xs text-[#91A5BA] leading-relaxed">
                    Click any district polygon on the map to inspect daily, weekly, and monthly
                    precipitation, flood and drought risk indicators, dry/wet streaks, and cluster
                    profile.
                  </p>

                  {topActiveDistricts.length > 0 && (
                    <div className="space-y-2 pt-2 border-t border-white/[0.07]">
                      <div className="text-[11px] font-mono uppercase tracking-wider text-[#32D9F0]">
                        Highest {metric === 'departure' ? 'Departure' : 'Rainfall'} Districts
                      </div>
                      <div className="space-y-1.5">
                        {topActiveDistricts.map((d) => {
                          const targetPoly = renderedPolygons.find((p) => p.code === d.district_code);
                          return (
                            <button
                              key={d.district_code}
                              type="button"
                              disabled={!targetPoly}
                              onClick={() => {
                                if (targetPoly) handleSelectPolygon(targetPoly);
                              }}
                              className="flex w-full items-center justify-between rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 text-left text-xs hover:border-[#32D9F0]/35 hover:bg-white/[0.05] transition-colors cursor-pointer disabled:opacity-50"
                            >
                              <div className="min-w-0">
                                <div className="font-medium text-[#F4F8FC] truncate">
                                  {d.district_name}
                                </div>
                                <div className="text-[10px] text-[#91A5BA] truncate">
                                  {d.state_name}
                                </div>
                              </div>
                              <span className="font-mono text-[11px] text-[#32D9F0] shrink-0">
                                {metric === 'departure'
                                  ? `${(d.departure_pct ?? 0) > 0 ? '+' : ''}${d.departure_pct}%`
                                  : formatMeasure(metric === 'actual' ? d.observed_mm : d.normal_mm)}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {metric === 'departure' ? (
        <RainfallCategoryLegend />
      ) : (
        <div className="glass-surface rounded-xl px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
          <span className="font-mono uppercase tracking-wider text-[#91A5BA]">
            {metric === 'actual' ? 'Observed Cumulative Intensity' : 'Normal Cumulative Intensity'}
          </span>
          <div className="flex items-center gap-2">
            <span className="text-[#91A5BA]">0 {preferences.unit}</span>
            <div className="flex h-2.5 w-44 overflow-hidden rounded-full border border-white/10">
              <span className="flex-1 bg-[#1E1B4B]" />
              <span className="flex-1 bg-[#1E3A5F]" />
              <span className="flex-1 bg-[#2563EB]" />
              <span className="flex-1 bg-[#20D6A0]" />
              <span className="flex-1 bg-[#32D9F0]" />
              <span className="flex-1 bg-[#7DD3FC]" />
            </div>
            <span className="font-mono text-[#32D9F0]">{formatMeasure(maxIntensityValue)}+</span>
          </div>
        </div>
      )}
    </div>
  );
}
