import { motion } from 'framer-motion';
import { ArrowDown, ArrowRight, BrainCircuit, Database, LayoutDashboard, Radar, Workflow } from 'lucide-react';

const PIPELINE_STEPS = [
  {
    title: 'Historical Datasets',
    detail: 'Gridded IMD precipitation records & official district polygon boundaries.',
    Icon: Database,
    accent: '#32D9F0',
  },
  {
    title: 'Data Processing',
    detail: 'Spatial zonal aggregation, missing-value QA, and climatological baseline alignment.',
    Icon: Workflow,
    accent: '#437CFF',
  },
  {
    title: 'Machine Learning',
    detail: 'Anomaly detection, clustering, dimensionality reduction, and ensemble forecasting.',
    Icon: BrainCircuit,
    accent: '#20D6A0',
  },
  {
    title: 'Climate Intelligence',
    detail: 'District risk scoring, seasonal departure mapping, and agricultural stress context.',
    Icon: Radar,
    accent: '#32D9F0',
  },
  {
    title: 'Interactive Dashboard',
    detail: 'Transparent API-driven visualization, district exploration, and automated reports.',
    Icon: LayoutDashboard,
    accent: '#20D6A0',
  },
];

export function HowItWorksSection() {
  return (
    <section className="relative py-20 sm:py-28 border-t border-white/[0.06] bg-[#081626]/25">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto">
          <span className="text-xs font-mono uppercase tracking-[0.18em] text-[#32D9F0]">
            Architecture Pipeline
          </span>
          <h2 className="mt-3 font-[var(--font-display)] text-3xl sm:text-4xl font-semibold tracking-tight text-[#F4F8FC]">
            How VARSHAAI Transforms Raw Observations into Decisions
          </h2>
        </div>

        <div className="mt-14 flex flex-col lg:flex-row items-stretch justify-between gap-4">
          {PIPELINE_STEPS.map((step, idx) => {
            const { Icon } = step;
            const isLast = idx === PIPELINE_STEPS.length - 1;
            return (
              <div key={step.title} className="flex flex-col lg:flex-row items-center flex-1 gap-4">
                <motion.div
                  initial={{ opacity: 0, y: 16 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.25 }}
                  transition={{ duration: 0.45, delay: idx * 0.08 }}
                  className="glass-surface glass-surface-hover w-full h-full rounded-2xl p-5 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <div
                        className="flex h-10 w-10 items-center justify-center rounded-xl border"
                        style={{
                          borderColor: `${step.accent}44`,
                          backgroundColor: `${step.accent}18`,
                          color: step.accent,
                        }}
                      >
                        <Icon className="h-5 w-5" />
                      </div>
                      <span className="font-mono text-xs text-[#91A5BA]">0{idx + 1}</span>
                    </div>
                    <h3 className="mt-4 font-[var(--font-display)] text-base font-semibold text-[#F4F8FC]">
                      {step.title}
                    </h3>
                    <p className="mt-2 text-xs leading-relaxed text-[#91A5BA]">{step.detail}</p>
                  </div>
                </motion.div>

                {!isLast && (
                  <div className="shrink-0 text-[#32D9F0]/60">
                    <ArrowRight className="hidden lg:block h-5 w-5" />
                    <ArrowDown className="lg:hidden h-5 w-5" />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
