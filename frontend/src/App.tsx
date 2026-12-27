import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ShaderGradientBackground } from '@/components/three/ShaderGradientBackground';
import { DashboardPreferencesProvider } from '@/hooks/useDashboardPreferences';
import { DashboardLayout } from '@/layouts/DashboardLayout';
import { AgriculturePage } from '@/pages/AgriculturePage';
import { AnalyticsPage } from '@/pages/AnalyticsPage';
import { AnomaliesPage } from '@/pages/AnomaliesPage';
import { ClustersPage } from '@/pages/ClustersPage';
import { DashboardOverviewPage } from '@/pages/DashboardOverviewPage';
import { DistrictIntelligencePage } from '@/pages/DistrictIntelligencePage';
import { IndiaMapPage } from '@/pages/IndiaMapPage';
import { LandingPage } from '@/pages/LandingPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { PredictionsPage } from '@/pages/PredictionsPage';
import { ReportsPage } from '@/pages/ReportsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      gcTime: 5 * 60_000,
      retry: false,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <DashboardPreferencesProvider>
        <BrowserRouter>
          <div className="relative min-h-screen bg-[#050914] text-[#F4F8FC]">
            <ShaderGradientBackground />
            <div className="relative z-10">
              <Routes>
                <Route path="/" element={<LandingPage />} />

                <Route element={<DashboardLayout />}>
                  <Route path="/dashboard" element={<DashboardOverviewPage />} />
                  <Route path="/dashboard/analytics" element={<AnalyticsPage />} />
                  <Route path="/dashboard/map" element={<IndiaMapPage />} />
                  <Route path="/dashboard/anomalies" element={<AnomaliesPage />} />
                  <Route path="/dashboard/predictions" element={<PredictionsPage />} />
                  <Route path="/dashboard/clusters" element={<ClustersPage />} />
                  <Route path="/dashboard/agriculture" element={<AgriculturePage />} />
                  <Route path="/dashboard/reports" element={<ReportsPage />} />
                  <Route path="/dashboard/datasets" element={<Navigate to="/dashboard" replace />} />
                  <Route path="/dashboard/models" element={<Navigate to="/dashboard" replace />} />
                  <Route path="/district/:districtId" element={<DistrictIntelligencePage />} />
                </Route>

                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </div>
          </div>
        </BrowserRouter>
      </DashboardPreferencesProvider>
    </QueryClientProvider>
  );
}

export default App;
