import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, Cpu } from 'lucide-react';
import { HeroEarthExperience } from '@/components/three/HeroEarthExperience';
import type { BackendConnectionState, BackendHealthResponse } from '@/types/climate';

interface HeroSectionProps {
  backendStatus: BackendConnectionState;
  healthData?: BackendHealthResponse & { databaseObservations?: number };
  onRetryHealth: () => void;
}

export function HeroSection({ backendStatus, healthData }: HeroSectionProps) {
  const isOnline = backendStatus === 'connected';

  return (
    <section
      id="home"
      className="relative min-h-[92vh] overflow-hidden pt-28 pb-12 sm:pt-32 sm:pb-20 flex items-center"
    >
      <div
        className="pointer-events-none absolute inset-0 atmos-grid opacity-20"
        style={{
          maskImage: 'radial-gradient(ellipse 80% 70% at 50% 45%, black 35%, transparent 100%)',
          WebkitMaskImage:
            'radial-gradient(ellipse 80% 70% at 50% 45%, black 35%, transparent 100%)',
        }}
      />

      <div className="relative z-10 mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 items-center gap-8 lg:gap-10">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: 'easeOut' }}
            className="lg:col-span-6 space-y-6"
          >
            <div className="inline-flex items-center gap-2.5 rounded-full border border-white/15 bg-[#081626]/65 px-4 py-1.5 text-xs text-[#91A5BA] backdrop-blur-xl shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]">
              <span
                className={`h-2 w-2 rounded-full ${
                  isOnline
                    ? 'bg-[#20D6A0] shadow-[0_0_8px_#20D6A0]'
                    : 'bg-amber-400'
                }`}
              />
              {isOnline && healthData?.databaseObservations ? (
                <span>
                  Live Intelligence ·{' '}
                  <strong className="font-semibold tabular-nums text-[#F4F8FC]">
                    {healthData.databaseObservations.toLocaleString()}
                  </strong>{' '}
                  verified records · 728 Districts
                </span>
              ) : (
                <span>India Rainfall Intelligence Platform · 728 Districts</span>
              )}
            </div>

            <h1 className="font-[var(--font-display)] text-4xl sm:text-5xl lg:text-6xl font-semibold tracking-tight text-[#F4F8FC] leading-[1.07]">
              Understanding Rainfall.
              <br />
              <span className="bg-gradient-to-r from-[#32D9F0] via-[#6AA4FF] to-[#20D6A0] bg-clip-text text-transparent">
                Predicting Tomorrow.
              </span>
            </h1>

            <p className="max-w-xl text-base sm:text-lg text-[#91A5BA] leading-relaxed">
              Transforming India&apos;s multi-year IMD and CHIRPS precipitation records into
              district-level climate analytics, anomaly detection, and ML rainfall intelligence.
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-1">
              <Link
                to="/dashboard"
                className="group inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#32D9F0] via-[#437CFF] to-[#20D6A0] px-6 py-3 text-sm font-semibold text-[#050914] shadow-[0_0_30px_-6px_rgba(50,217,240,0.55)] hover:brightness-110 transition-all"
              >
                <span>Open Dashboard</span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>

              <a
                href="#technology"
                className="glass-surface glass-surface-hover inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-medium text-[#F4F8FC]"
              >
                <Cpu className="h-4 w-4 text-[#20D6A0]" />
                Explore Models
              </a>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.8, delay: 0.1, ease: 'easeOut' }}
            className="lg:col-span-6"
          >
            <HeroEarthExperience />
          </motion.div>
        </div>
      </div>
    </section>
  );
}
