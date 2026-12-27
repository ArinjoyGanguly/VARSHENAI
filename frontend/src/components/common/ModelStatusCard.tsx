import { Cpu } from 'lucide-react';
import type { ModelStatusInfo } from '@/types/climate';

interface ModelStatusCardProps {
  model: ModelStatusInfo;
}

export function ModelStatusCard({ model }: ModelStatusCardProps) {
  const isReady = model.status === 'ready';

  return (
    <div className="glass-surface glass-surface-hover rounded-xl p-5 flex flex-col justify-between gap-4">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#32D9F0]/25 bg-[#32D9F0]/10 text-[#32D9F0]">
              <Cpu className="h-4 w-4" />
            </div>
            <div>
              <h4 className="font-[var(--font-display)] text-base font-semibold text-[#F4F8FC]">
                {model.name}
              </h4>
              <span className="text-[11px] font-medium text-[#91A5BA]">{model.category}</span>
            </div>
          </div>

          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
              isReady
                ? 'border-[#20D6A0]/30 bg-[#20D6A0]/10 text-[#20D6A0]'
                : 'border-white/10 bg-white/5 text-[#91A5BA]'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isReady ? 'bg-[#20D6A0]' : 'bg-amber-400/80'
              }`}
            />
            {isReady ? 'Ready' : 'Awaiting Backend'}
          </span>
        </div>

        <p className="mt-3 text-xs leading-relaxed text-[#91A5BA]">{model.description}</p>
      </div>

      <div className="space-y-3 border-t border-white/[0.06] pt-3">
        <div>
          <div className="text-[10px] font-mono uppercase tracking-wider text-[#91A5BA]">
            Input Features
          </div>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {model.inputs.map((input) => (
              <span
                key={input}
                className="rounded-md border border-white/10 bg-white/[0.03] px-2 py-0.5 text-[11px] text-[#F4F8FC]/85"
              >
                {input}
              </span>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          {model.metrics.map((m) => (
            <div
              key={m.label}
              className="rounded-lg border border-white/[0.06] bg-[#050914]/60 px-2.5 py-2"
            >
              <div className="text-[10px] text-[#91A5BA] truncate">{m.label}</div>
              <div className="mt-0.5 font-mono text-xs font-medium text-[#F4F8FC]">
                {m.value ?? 'Pending API'}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
