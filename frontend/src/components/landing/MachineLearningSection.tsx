import { motion } from 'framer-motion';
import { Cpu } from 'lucide-react';
import { useModelsQuery, useBackendHealth } from '@/hooks/useClimateQueries';
import { ML_PIPELINE_MODELS } from '@/utils/constants';

export function MachineLearningSection() {
  const { connectionState } = useBackendHealth();
  const isConnected = connectionState === 'connected';
  const modelsQuery = useModelsQuery(isConnected);

  const models =
    isConnected && modelsQuery.data && modelsQuery.data.length > 0
      ? modelsQuery.data
      : ML_PIPELINE_MODELS;

  return (
    <section id="technology" className="relative py-20 sm:py-24 border-t border-white/[0.06]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <span className="text-xs font-mono uppercase tracking-[0.18em] text-[#437CFF]">
            Trained Machine Learning Engine
          </span>
          <h2 className="mt-2.5 font-[var(--font-display)] text-3xl sm:text-4xl font-semibold tracking-tight text-[#F4F8FC]">
            Five Specialized Climate Models
          </h2>
          <p className="mt-3 text-sm sm:text-base text-[#91A5BA] leading-relaxed">
            Trained on multi-year IMD gridded and district rainfall observations with chronological
            validation and zero future-data leakage.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {models.map((model, idx) => (
            <motion.article
              key={model.id}
              initial={{ opacity: 0, y: 14 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.4, delay: idx * 0.05 }}
              className="ghost-card rounded-2xl p-6 flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[#32D9F0]/25 bg-[#32D9F0]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#32D9F0]">
                    <Cpu className="h-3 w-3" />
                    {model.category}
                  </span>
                  <span
                    className={`text-[11px] font-mono ${
                      model.status === 'ready' ? 'text-[#20D6A0]' : 'text-[#91A5BA]'
                    }`}
                  >
                    {model.status === 'ready' ? 'Trained' : 'Ready'}
                  </span>
                </div>

                <h3 className="mt-4 font-[var(--font-display)] text-xl font-semibold text-[#F4F8FC]">
                  {model.name}
                </h3>
                <p className="mt-2 text-xs sm:text-sm text-[#91A5BA] leading-relaxed">
                  {model.description}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-2 pt-3 border-t border-white/[0.07]">
                {model.metrics.slice(0, 2).map((m) => (
                  <div key={m.label} className="rounded-lg bg-[#050914]/65 px-2.5 py-2">
                    <div className="text-[10px] text-[#91A5BA] truncate">{m.label}</div>
                    <div className="mt-0.5 font-mono text-xs font-medium text-[#F4F8FC] truncate">
                      {m.value ?? 'Trained'}
                    </div>
                  </div>
                ))}
              </div>
            </motion.article>
          ))}
        </div>
      </div>
    </section>
  );
}
