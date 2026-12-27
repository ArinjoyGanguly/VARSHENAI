import { LandingNavbar } from '@/components/landing/LandingNavbar';
import { HeroSection } from '@/components/landing/HeroSection';
import { ProblemSection } from '@/components/landing/ProblemSection';
import { FeaturesSection } from '@/components/landing/FeaturesSection';
import { HowItWorksSection } from '@/components/landing/HowItWorksSection';
import { MachineLearningSection } from '@/components/landing/MachineLearningSection';
import { DataTransparencySection } from '@/components/landing/DataTransparencySection';
import { SdgSection } from '@/components/landing/SdgSection';
import { CtaAndFooter } from '@/components/landing/CtaAndFooter';
import { useBackendHealth } from '@/hooks/useClimateQueries';

export function LandingPage() {
  const { connectionState, data: healthData, refetch } = useBackendHealth();

  return (
    <div className="min-h-screen bg-transparent text-[#F4F8FC]">
      <LandingNavbar />
      <main>
        <HeroSection
          backendStatus={connectionState}
          healthData={healthData}
          onRetryHealth={() => void refetch()}
        />
        <ProblemSection />
        <FeaturesSection />
        <HowItWorksSection />
        <MachineLearningSection />
        <DataTransparencySection />
        <SdgSection />
      </main>
      <CtaAndFooter />
    </div>
  );
}
