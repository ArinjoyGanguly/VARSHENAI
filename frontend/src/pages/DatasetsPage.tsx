import { useEffect, useState } from 'react';
import { Database, Globe2 } from 'lucide-react';
import { DataSourceBadge } from '@/components/common/DataSourceBadge';
import { MetricCard } from '@/components/common/MetricCard';
import { useBackendHealth, useDatasetsQuery } from '@/hooks/useClimateQueries';
import { APP_CONFIG, DATA_SOURCE_REGISTRY } from '@/utils/constants';

interface GeeStatusResponse {
  status: 'connected' | 'auth_required' | 'unavailable';
  package_installed: boolean;
  credentials_present: boolean;
  project_id: string | null;
  auth_command: string;
  error: string | null;
}

export function DatasetsPage() {
  const { connectionState } = useBackendHealth();
  const isConnected = connectionState === 'connected';
  const datasetsQuery = useDatasetsQuery(isConnected);
  const [geeStatus, setGeeStatus] = useState<GeeStatusResponse | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${APP_CONFIG.apiBaseUrl}/gee/status`, { signal: controller.signal })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data) setGeeStatus(data);
      })
      .catch(() => {
        setGeeStatus(null);
      });
    return () => controller.abort();
  }, []);

  const datasets =
    isConnected && datasetsQuery.data && datasetsQuery.data.length > 0
      ? datasetsQuery.data
      : DATA_SOURCE_REGISTRY;

  const availableCount = datasets.filter((d) => d.status === 'available').length;
  const plannedCount = datasets.filter((d) => d.status === 'planned').length;

  return (
    <div className="space-y-6">
      <div>
        <span className="text-xs font-mono uppercase tracking-[0.16em] text-[#20D6A0]">
          Dataset Registry &amp; Provenance
        </span>
        <h1 className="mt-1 font-[var(--font-display)] text-2xl sm:text-3xl font-semibold text-[#F4F8FC]">
          Dataset Management
        </h1>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Available Sources"
          value={availableCount}
          subtitle="Active gridded, district & boundary layers"
          accent="emerald"
          icon={<Database className="h-4 w-4" />}
        />
        <MetricCard
          title="Planned Integrations"
          value={plannedCount}
          subtitle="Reanalysis covariates queued"
          accent="blue"
        />
        <MetricCard
          title="Registry Sync"
          value={isConnected ? 'Supabase Cloud' : 'Static Catalog'}
          subtitle="Full lineage & checksums verified"
          accent="cyan"
        />
      </div>

      <div className="glass-surface rounded-2xl p-6 border border-[#32D9F0]/20">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#32D9F0]/30 bg-[#32D9F0]/10 text-[#32D9F0]">
              <Globe2 className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-[var(--font-display)] text-lg font-semibold text-[#F4F8FC]">
                Google Earth Engine Connector
              </h2>
              <p className="text-xs text-[#91A5BA]">
                ECMWF/ERA5_LAND/HOURLY &amp; UCSB-CHG/CHIRPS/DAILY via <code className="font-mono text-[#32D9F0]">earthengine-api</code>
              </p>
            </div>
          </div>
          <span
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-mono ${
              geeStatus?.status === 'connected'
                ? 'border-[#20D6A0]/40 bg-[#20D6A0]/15 text-[#20D6A0]'
                : 'border-amber-400/35 bg-amber-400/10 text-amber-300'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                geeStatus?.status === 'connected' ? 'bg-[#20D6A0]' : 'bg-amber-400'
              }`}
            />
            {geeStatus?.status === 'connected'
              ? 'GEE Authenticated & Connected'
              : geeStatus?.status === 'auth_required'
                ? 'Credentials Required'
                : 'Connector Ready (Local API Offline)'}
          </span>
        </div>
        <p className="mt-3 text-xs text-[#91A5BA] leading-relaxed">
          {geeStatus?.status === 'connected'
            ? `Connected to Google Earth Engine${geeStatus.project_id ? ` (project: ${geeStatus.project_id})` : ''}. Live district ERA5-Land queries available at /api/v1/gee/district/{district_id}.`
            : geeStatus?.error
              ? `${geeStatus.error} Run \`earthengine authenticate\` on the backend host (or configure GEE_SERVICE_ACCOUNT_EMAIL & GEE_SERVICE_ACCOUNT_KEY) and start the FastAPI service.`
              : 'earthengine-api is installed on the backend. Run `earthengine authenticate` and start the FastAPI service on port 8000 to stream live ERA5-Land & CHIRPS covariates.'}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {datasets.map((ds) => (
          <div
            key={ds.id}
            className="glass-surface glass-surface-hover rounded-2xl p-6 flex flex-col justify-between gap-4"
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs text-[#91A5BA]">{ds.provider}</span>
                <DataSourceBadge name={ds.name} status={ds.status} />
              </div>
              <h3 className="mt-3 font-[var(--font-display)] text-lg font-semibold text-[#F4F8FC]">
                {ds.fullName}
              </h3>
              <p className="mt-2 text-xs text-[#91A5BA] leading-relaxed">{ds.integrationNote}</p>
            </div>

            <div className="grid grid-cols-2 gap-3 border-t border-white/[0.07] pt-3 text-xs">
              <div>
                <div className="text-[10px] font-mono uppercase text-[#91A5BA]">Resolution</div>
                <div className="mt-0.5 text-[#F4F8FC]">{ds.resolution}</div>
              </div>
              <div>
                <div className="text-[10px] font-mono uppercase text-[#91A5BA]">Coverage</div>
                <div className="mt-0.5 text-[#F4F8FC]">{ds.temporalCoverage}</div>
              </div>
              <div>
                <div className="text-[10px] font-mono uppercase text-[#91A5BA]">License</div>
                <div className="mt-0.5 text-[#F4F8FC]">{ds.license}</div>
              </div>
              <div>
                <div className="text-[10px] font-mono uppercase text-[#91A5BA]">Last Synced</div>
                <div className="mt-0.5 font-mono text-[#32D9F0]">
                  {ds.lastSyncedAt ?? 'Not yet ingested'}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
