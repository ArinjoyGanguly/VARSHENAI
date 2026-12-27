import { motion } from 'framer-motion';
import { CloudRain, Activity, SunMedium } from 'lucide-react';

const VARIABILITY_CHALLENGES = [
  {
    id: 'excess',
    title: 'Excess Rainfall',
    subtitle: 'Intense Convective Extremes',
    description:
      'High-intensity rainfall bursts over compressed timeframes overwhelm urban drainage, elevate river basin runoff, and trigger localized flash-flood risk across coastal belts, foothills, and river plains.',
    signal: 'Upper-tail departures & extreme multi-day accumulation',
    accent: '#32D9F0',
    Icon: CloudRain,
    bars: [28, 34, 41, 88, 95, 62, 38],
  },
  {
    id: 'deficiency',
    title: 'Rainfall Deficiency',
    subtitle: 'Prolonged Moisture Stress',
    description:
      'Delayed monsoon onset or extended mid-season breaks deplete topsoil moisture during critical sowing and flowering stages, creating acute vulnerability for rain-fed agricultural districts.',
    signal: 'Negative seasonal departures & consecutive dry-day streaks',
    accent: '#F59E0B',
    Icon: SunMedium,
    bars: [64, 52, 22, 16, 18, 24, 30],
  },
  {
    id: 'shifting',
    title: 'Changing Rainfall Patterns',
    subtitle: 'Sub-Seasonal Regime Shifts',
    description:
      'Even when seasonal totals appear near long-term averages, timing shifts—such as erratic June onset or late September withdrawal—alter regional water availability and planning reliability.',
    signal: 'Temporal redistribution & rising inter-annual variance',
    accent: '#20D6A0',
    Icon: Activity,
    bars: [22, 46, 32, 76, 35, 70, 58],
  },
];

export function ProblemSection() {
  return (
    <section className="relative py-20 sm:py-28 border-t border-white/[0.06]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl">
          <span className="text-xs font-mono uppercase tracking-[0.18em] text-[#32D9F0]">
            The Climate Challenge
          </span>
          <h2 className="mt-3 font-[var(--font-display)] text-3xl sm:text-4xl font-semibold tracking-tight text-[#F4F8FC]">
            India&apos;s Rainfall Is Defined by Spatial and Temporal Variability
          </h2>
          <p className="mt-4 text-sm sm:text-base text-[#91A5BA] leading-relaxed">
            Across India&apos;s diverse agro-climatic zones—from orographic Western Ghats corridors
            to semi-arid interior plateaus—sub-national averages mask severe district-level
            divergences. VARSHAAI models three core hydro-climatic failure modes without relying on
            oversimplified national aggregates.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6">
          {VARIABILITY_CHALLENGES.map((item, idx) => {
            const { Icon } = item;
            return (
              <motion.article
                key={item.id}
                initial={{ opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.5, delay: idx * 0.1 }}
                className="ghost-card rounded-2xl p-6 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between gap-3">
                    <div
                      className="flex h-11 w-11 items-center justify-center rounded-xl border"
                      style={{
                        borderColor: `${item.accent}44`,
                        backgroundColor: `${item.accent}18`,
                        color: item.accent,
                      }}
                    >
                      <Icon className="h-5 w-5" />
                    </div>
                    <span className="font-mono text-[11px] text-[#91A5BA]">0{idx + 1}</span>
                  </div>

                  <h3 className="mt-5 font-[var(--font-display)] text-xl font-semibold text-[#F4F8FC]">
                    {item.title}
                  </h3>
                  <p className="mt-1 text-xs font-medium uppercase tracking-wider text-[#91A5BA]">
                    {item.subtitle}
                  </p>
                  <p className="mt-3 text-sm text-[#91A5BA] leading-relaxed">{item.description}</p>
                </div>

                {/* Illustrative qualitative profile (explicitly schematic, not data stats) */}
                <div className="mt-6 pt-5 border-t border-white/[0.07]">
                  <div className="flex items-end gap-1.5 h-12" aria-hidden="true">
                    {item.bars.map((height, barIdx) => (
                      <div
                        key={barIdx}
                        className="flex-1 rounded-t-sm transition-all"
                        style={{
                          height: `${height}%`,
                          backgroundColor: item.accent,
                          opacity: 0.25 + (height / 100) * 0.65,
                        }}
                      />
                    ))}
                  </div>
                  <div className="mt-2.5 flex items-center justify-between text-[11px] text-[#91A5BA]">
                    <span>{item.signal}</span>
                  </div>
                </div>
              </motion.article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
