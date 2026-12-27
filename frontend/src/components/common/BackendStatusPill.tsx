import { Cloud, CloudOff, RefreshCw } from 'lucide-react';
import type { BackendConnectionState } from '@/types/climate';

interface BackendStatusPillProps {
  status: BackendConnectionState;
  onRetry?: () => void;
  compact?: boolean;
  className?: string;
}

export function BackendStatusPill({
  status,
  onRetry,
  compact = false,
  className = '',
}: BackendStatusPillProps) {
  const isConnected = status === 'connected';
  const isChecking = status === 'checking';

  const statusConfig = isConnected
    ? {
        dot: 'bg-[#20D6A0] shadow-[0_0_8px_rgba(32,214,160,0.8)]',
        border: 'border-[#20D6A0]/30',
        bg: 'bg-[#20D6A0]/10',
        text: 'text-[#20D6A0]',
        label: compact ? 'Supabase Live' : 'Supabase Cloud Connected',
        Icon: Cloud,
      }
    : isChecking
      ? {
          dot: 'bg-[#32D9F0] animate-pulse',
          border: 'border-[#32D9F0]/30',
          bg: 'bg-[#32D9F0]/10',
          text: 'text-[#32D9F0]',
          label: compact ? 'Connecting' : 'Connecting to Cloud...',
          Icon: RefreshCw,
        }
      : {
          dot: 'bg-amber-400/90',
          border: 'border-amber-400/25',
          bg: 'bg-amber-500/8',
          text: 'text-amber-300',
          label: compact ? 'Reconnect' : 'Cloud Connection Interrupted',
          Icon: CloudOff,
        };

  const { Icon } = statusConfig;

  return (
    <div
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium backdrop-blur-md transition-colors ${statusConfig.bg} ${statusConfig.border} ${className}`}
      role="status"
      aria-live="polite"
    >
      <span className={`h-2 w-2 rounded-full ${statusConfig.dot}`} />
      <Icon className={`h-3.5 w-3.5 ${statusConfig.text} ${isChecking ? 'animate-spin' : ''}`} />
      <span className="text-[#F4F8FC]/90">{statusConfig.label}</span>
      {!isConnected && !isChecking && onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="ml-1 rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[11px] text-[#91A5BA] hover:border-[#32D9F0]/40 hover:text-[#F4F8FC] transition-colors cursor-pointer"
          title="Reconnect to Supabase"
        >
          Retry
        </button>
      )}
    </div>
  );
}
