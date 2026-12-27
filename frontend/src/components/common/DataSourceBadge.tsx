import type { DatasetAvailabilityStatus } from '@/types/climate';

interface DataSourceBadgeProps {
  name: string;
  status: DatasetAvailabilityStatus;
  resolution?: string;
}

const STATUS_STYLES: Record<
  DatasetAvailabilityStatus,
  { badge: string; dot: string; text: string }
> = {
  available: {
    badge: 'border-[#20D6A0]/30 bg-[#20D6A0]/10 text-[#20D6A0]',
    dot: 'bg-[#20D6A0]',
    text: 'Available',
  },
  planned: {
    badge: 'border-[#437CFF]/30 bg-[#437CFF]/10 text-[#8FB2FF]',
    dot: 'bg-[#437CFF]',
    text: 'Planned',
  },
  syncing: {
    badge: 'border-[#32D9F0]/30 bg-[#32D9F0]/10 text-[#32D9F0]',
    dot: 'bg-[#32D9F0] animate-pulse',
    text: 'Syncing',
  },
};

export function DataSourceBadge({ name, status, resolution }: DataSourceBadgeProps) {
  const style = STATUS_STYLES[status];

  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${style.badge}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      <span>{name}</span>
      {resolution && <span className="opacity-70 font-mono text-[10px]">({resolution})</span>}
      <span className="rounded bg-black/25 px-1.5 py-0.5 text-[10px] uppercase tracking-wider">
        {style.text}
      </span>
    </span>
  );
}
