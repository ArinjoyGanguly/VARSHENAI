import { motion } from 'framer-motion';
import { Database, ShieldCheck } from 'lucide-react';
import { DataSourceBadge } from '@/components/common/DataSourceBadge';
import { DATA_SOURCE_REGISTRY } from '@/utils/constants';

export function DataTransparencySection() {
  return (
    <section
      id="data-sources"
      className="relative py-20 sm:py-28 border-t border-white/[0.06] bg-[#081626]/25"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
          <div className="max-w-2xl">
            <span className="text-xs font-mono uppercase tracking-[0.18em] text-[#20D6A0]">
              Data Transparency &amp; Provenance
            </span>
            <h2 className="mt-3 font-[var(--font-display)] text-3xl sm:text-4xl font-semibold tracking-tight text-[#F4F8FC]">
              Grounded in Scientific Datasets—With Clear Integration Status
            </h2>
            <p className="mt-4 text-sm sm:text-base text-[#91A5BA] leading-relaxed">
              VARSHAAI separates core available datasets from planned external integrations so
              researchers and decision-makers always know the exact spatial resolution, provenance,
              and availability of every layer.
            </p>
          </div>

          <div className="glass-surface inline-flex items-center gap-2.5 rounded-xl px-4 py-3 text-xs text-[#91A5BA]">
            <ShieldCheck className="h-4 w-4 text-[#20D6A0] shrink-0" />
            <span>Zero fabricated charts or synthetic baseline figures</span>
          </div>
        </div>

        <div className="mt-12 grid grid-cols-1 md:grid-cols-2 gap-6">
          {DATA_SOURCE_REGISTRY.map((ds, idx) => (
            <motion.div
              key={ds.id}
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.25 }}
              transition={{ duration: 0.45, delay: idx * 0.06 }}
              className="glass-surface glass-surface-hover rounded-2xl p-6 flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="inline-flex items-center gap-2 text-xs font-mono text-[#91A5BA]">
                    <Database className="h-3.5 w-3.5 text-[#32D9F0]" />
                    <span>{ds.provider}</span>
                  </div>
                  <DataSourceBadge name={ds.name} status={ds.status} />
                </div>

                <h3 className="mt-4 font-[var(--font-display)] text-lg font-semibold text-[#F4F8FC]">
                  {ds.fullName}
                </h3>
                <p className="mt-2 text-xs sm:text-sm text-[#91A5BA] leading-relaxed">
                  {ds.integrationNote}
                </p>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-4 border-t border-white/[0.07] text-xs">
                <div>
                  <div className="text-[10px] font-mono uppercase text-[#91A5BA]">Resolution</div>
                  <div className="mt-0.5 text-[#F4F8FC] font-medium">{ds.resolution}</div>
                </div>
                <div>
                  <div className="text-[10px] font-mono uppercase text-[#91A5BA]">Coverage</div>
                  <div className="mt-0.5 text-[#F4F8FC] font-medium">{ds.temporalCoverage}</div>
                </div>
                <div className="col-span-2 sm:col-span-1">
                  <div className="text-[10px] font-mono uppercase text-[#91A5BA]">License</div>
                  <div className="mt-0.5 text-[#F4F8FC] font-medium truncate">{ds.license}</div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
