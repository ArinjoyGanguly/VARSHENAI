import { motion } from 'framer-motion';
import { Building2, Globe2, Wheat } from 'lucide-react';

const SDG_GOALS = [
  {
    code: 'SDG 13',
    title: 'Climate Action',
    description:
      'Strengthens district-level climate resilience and early awareness of shifting monsoon extremes through transparent, data-driven monitoring.',
    accent: '#20D6A0',
    Icon: Globe2,
  },
  {
    code: 'SDG 2',
    title: 'Zero Hunger',
    description:
      'Supports sustainable food systems by linking rainfall variability, dry-spell risk, and soil-moisture proxies to regional agricultural planning.',
    accent: '#F59E0B',
    Icon: Wheat,
  },
  {
    code: 'SDG 11',
    title: 'Sustainable Cities and Communities',
    description:
      'Equips municipal and district authorities with localized extreme-rainfall anomaly detection for flood preparedness and resilient infrastructure.',
    accent: '#32D9F0',
    Icon: Building2,
  },
];

export function SdgSection() {
  return (
    <section id="about" className="relative py-20 sm:py-28 border-t border-white/[0.06]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <span className="text-xs font-mono uppercase tracking-[0.18em] text-[#20D6A0]">
            Global Impact Alignment
          </span>
          <h2 className="mt-3 font-[var(--font-display)] text-3xl sm:text-4xl font-semibold tracking-tight text-[#F4F8FC]">
            Aligned with UN Sustainable Development Goals
          </h2>
        </div>

        <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6">
          {SDG_GOALS.map((sdg, idx) => {
            const { Icon } = sdg;
            return (
              <motion.div
                key={sdg.code}
                initial={{ opacity: 0, y: 16 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.45, delay: idx * 0.08 }}
                className="glass-surface glass-surface-hover rounded-2xl p-6"
              >
                <div className="flex items-center justify-between">
                  <span
                    className="rounded-lg border px-2.5 py-1 font-mono text-xs font-semibold"
                    style={{
                      borderColor: `${sdg.accent}44`,
                      backgroundColor: `${sdg.accent}15`,
                      color: sdg.accent,
                    }}
                  >
                    {sdg.code}
                  </span>
                  <Icon className="h-5 w-5" style={{ color: sdg.accent }} />
                </div>

                <h3 className="mt-5 font-[var(--font-display)] text-xl font-semibold text-[#F4F8FC]">
                  {sdg.code} — {sdg.title}
                </h3>
                <p className="mt-2.5 text-sm text-[#91A5BA] leading-relaxed">{sdg.description}</p>
              </motion.div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
