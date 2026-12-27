import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import {
  AlertOctagon,
  ArrowLeft,
  BarChart3,
  FileText,
  Layers,
  LayoutDashboard,
  Map,
  Menu,
  SlidersHorizontal,
  Sprout,
  TrendingUp,
  X,
} from 'lucide-react';
import { BackendStatusPill } from '@/components/common/BackendStatusPill';
import { DateRangeSelector } from '@/components/common/DateRangeSelector';
import { DistrictSearch } from '@/components/common/DistrictSearch';
import { VarshaaiLogo } from '@/components/common/VarshaaiLogo';
import { useBackendHealth } from '@/hooks/useClimateQueries';
import { useDashboardPreferences } from '@/hooks/useDashboardPreferences';

const SIDEBAR_ITEMS = [
  { label: 'Overview', to: '/dashboard', Icon: LayoutDashboard, end: true },
  { label: 'India Heatmap', to: '/dashboard/map', Icon: Map },
  { label: 'Analytics', to: '/dashboard/analytics', Icon: BarChart3 },
  { label: 'Anomaly Monitor', to: '/dashboard/anomalies', Icon: AlertOctagon },
  { label: 'Prediction Center', to: '/dashboard/predictions', Icon: TrendingUp },
  { label: 'District Clusters', to: '/dashboard/clusters', Icon: Layers },
  { label: 'Agriculture', to: '/dashboard/agriculture', Icon: Sprout },
  { label: 'Reports', to: '/dashboard/reports', Icon: FileText },
];

export function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [prefsOpen, setPrefsOpen] = useState(false);

  const { connectionState, refetch } = useBackendHealth();
  const { dateRange, setDateRange, preferences, updatePreferences, searchQuery, setSearchQuery } =
    useDashboardPreferences();

  const navContent = (
    <div className="flex h-full flex-col justify-between py-5 px-3">
      <div className="space-y-6">
        <div className="px-2 flex items-center justify-between">
          <Link to="/" aria-label="Return to VARSHAAI landing page">
            <VarshaaiLogo size="sm" showTagline />
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden rounded-lg p-1.5 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="space-y-1" aria-label="Dashboard Navigation">
          {SIDEBAR_ITEMS.map(({ label, to, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                  isActive
                    ? 'border border-[#32D9F0]/35 bg-[#32D9F0]/12 text-[#F4F8FC] shadow-[0_0_20px_-10px_rgba(50,217,240,0.65)]'
                    : 'border border-transparent text-[#91A5BA] hover:bg-white/[0.04] hover:text-[#F4F8FC]'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon
                    className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#32D9F0]' : 'text-[#91A5BA]'}`}
                  />
                  <span>{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="space-y-2 border-t border-white/[0.07] pt-4 px-2">
        <Link
          to="/"
          className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-[#91A5BA] hover:bg-white/[0.04] hover:text-[#F4F8FC] transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Landing Page
        </Link>
        <div className="rounded-lg border border-white/[0.07] bg-white/[0.02] px-2.5 py-2 text-[11px] font-mono text-[#91A5BA]">
          {connectionState === 'connected' ? 'VARSHAAI · Supabase Cloud' : 'VARSHAAI · Climate Shell'}
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-transparent text-[#F4F8FC] flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r border-white/[0.08] bg-[#060C1A]/75 backdrop-blur-xl sticky top-0 h-screen overflow-y-auto">
        {navContent}
      </aside>

      {/* Mobile Sidebar Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/65 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative z-10 w-72 max-w-[85vw] border-r border-white/10 bg-[#060C1A] h-full overflow-y-auto">
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Header */}
        <header className="sticky top-0 z-30 glass-nav px-4 sm:px-6 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3 flex-1 min-w-[220px]">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                className="lg:hidden rounded-lg border border-white/10 bg-white/5 p-2 text-[#F4F8FC] cursor-pointer"
                aria-label="Open sidebar navigation"
              >
                <Menu className="h-4 w-4" />
              </button>

              <DistrictSearch
                value={searchQuery}
                onChange={setSearchQuery}
                backendStatus={connectionState}
                className="w-full max-w-sm"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <div className="hidden xl:block">
                <DateRangeSelector value={dateRange} onChange={setDateRange} compact />
              </div>

              <BackendStatusPill
                status={connectionState}
                onRetry={() => void refetch()}
                compact
              />

              {/* UI Preferences */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setPrefsOpen((o) => !o)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-[#081626]/80 px-2.5 py-1.5 text-xs text-[#91A5BA] hover:border-[#32D9F0]/40 hover:text-[#F4F8FC] transition-colors cursor-pointer"
                  aria-expanded={prefsOpen}
                  aria-label="User interface preferences"
                >
                  <SlidersHorizontal className="h-3.5 w-3.5 text-[#32D9F0]" />
                  <span className="hidden md:inline">Prefs</span>
                </button>

                {prefsOpen && (
                  <div className="absolute right-0 top-full mt-2 w-64 rounded-xl border border-white/10 bg-[#081626]/95 p-4 shadow-2xl backdrop-blur-xl space-y-3 z-50">
                    <div className="flex items-center justify-between border-b border-white/10 pb-2">
                      <span className="text-xs font-semibold text-[#F4F8FC]">UI Preferences</span>
                      <button
                        type="button"
                        onClick={() => setPrefsOpen(false)}
                        className="text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <label className="flex items-center justify-between text-xs text-[#91A5BA] cursor-pointer">
                      <span>Rainfall Units</span>
                      <select
                        value={preferences.unit}
                        onChange={(e) =>
                          updatePreferences({ unit: e.target.value as 'mm' | 'cm' })
                        }
                        className="rounded border border-white/15 bg-[#050914] px-2 py-1 text-xs text-[#F4F8FC]"
                      >
                        <option value="mm">Millimeters (mm)</option>
                        <option value="cm">Centimeters (cm)</option>
                      </select>
                    </label>

                    <label className="flex items-center justify-between text-xs text-[#91A5BA] cursor-pointer">
                      <span>Compact Spacing</span>
                      <input
                        type="checkbox"
                        checked={preferences.compactDensity}
                        onChange={(e) => updatePreferences({ compactDensity: e.target.checked })}
                        className="accent-[#32D9F0]"
                      />
                    </label>

                    <label className="flex items-center justify-between text-xs text-[#91A5BA] cursor-pointer">
                      <span>Motion Effects</span>
                      <input
                        type="checkbox"
                        checked={preferences.animationsEnabled}
                        onChange={(e) => updatePreferences({ animationsEnabled: e.target.checked })}
                        className="accent-[#32D9F0]"
                      />
                    </label>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Date selector row on smaller viewports */}
          <div className="mt-3 xl:hidden flex items-center justify-between gap-2 overflow-x-auto pb-1">
            <DateRangeSelector value={dateRange} onChange={setDateRange} compact />
          </div>
        </header>

        {/* Main Workspace Outlet */}
        <main
          className={`flex-1 atmos-radial-glow ${
            preferences.compactDensity ? 'p-4 sm:p-5 space-y-4' : 'p-4 sm:p-6 lg:p-8 space-y-6'
          }`}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
