import { Calendar } from 'lucide-react';
import type { DateRangeValue } from '@/types/climate';

interface DateRangeSelectorProps {
  value: DateRangeValue;
  onChange: (value: DateRangeValue) => void;
  compact?: boolean;
}

const PRESETS: Array<{ key: DateRangeValue['preset']; label: string; start: string; end: string }> = [
  { key: 'monsoon', label: '2026 Season', start: '2026-08-19', end: '2026-12-18' },
  { key: '30d', label: '2025 JJAS', start: '2025-06-01', end: '2025-09-30' },
  { key: '7d', label: '2025 Year', start: '2025-01-01', end: '2025-12-31' },
  { key: 'annual', label: '2021–2026', start: '2021-01-01', end: '2026-12-18' },
];

export function DateRangeSelector({ value, onChange, compact = false }: DateRangeSelectorProps) {
  return (
    <div className="inline-flex flex-wrap items-center gap-2">
      <div className="inline-flex items-center rounded-lg border border-white/10 bg-[#081626]/80 p-1">
        {PRESETS.map((preset) => {
          const active = value.preset === preset.key;
          return (
            <button
              key={preset.key}
              type="button"
              onClick={() =>
                onChange({
                  preset: preset.key,
                  startDate: preset.start,
                  endDate: preset.end,
                })
              }
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                active
                  ? 'bg-[#32D9F0]/15 text-[#32D9F0] border border-[#32D9F0]/30'
                  : 'text-[#91A5BA] hover:text-[#F4F8FC] border border-transparent'
              }`}
            >
              {preset.label}
            </button>
          );
        })}
      </div>

      {!compact && (
        <div className="inline-flex items-center gap-2 rounded-lg border border-white/10 bg-[#081626]/80 px-2.5 py-1.5 text-xs text-[#91A5BA]">
          <Calendar className="h-3.5 w-3.5 text-[#32D9F0]" />
          <input
            type="date"
            value={value.startDate}
            aria-label="Start date"
            onChange={(e) =>
              onChange({ ...value, preset: 'custom', startDate: e.target.value })
            }
            className="bg-transparent text-xs text-[#F4F8FC] focus:outline-none [color-scheme:dark]"
          />
          <span>to</span>
          <input
            type="date"
            value={value.endDate}
            aria-label="End date"
            onChange={(e) =>
              onChange({ ...value, preset: 'custom', endDate: e.target.value })
            }
            className="bg-transparent text-xs text-[#F4F8FC] focus:outline-none [color-scheme:dark]"
          />
        </div>
      )}
    </div>
  );
}
