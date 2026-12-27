import { RefreshCw, Server } from 'lucide-react';
import type { BackendConnectionState } from '@/types/climate';
import { APP_CONFIG } from '@/utils/constants';

interface BackendBannerProps {
  status: BackendConnectionState;
  onRetry: () => void;
  endpointHint?: string;
}

export function BackendBanner({ status, onRetry, endpointHint }: BackendBannerProps) {
  if (status === 'connected') return null;

  return (
    <div className="glass-surface rounded-xl border border-amber-400/20 bg-amber-500/[0.04] px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div className="flex items-start sm:items-center gap-3">
        <div className="mt-0.5 sm:mt-0 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-amber-400/30 bg-amber-400/10 text-amber-300">
          <Server className="h-4 w-4" />
        </div>
        <div className="text-xs">
          <div className="font-medium text-[#F4F8FC]">
            {status === 'checking'
              ? 'Checking connection to VARSHAAI backend...'
              : 'Backend Climate API Not Connected'}
          </div>
          <p className="mt-0.5 text-[#91A5BA]">
            Configured endpoint: <code className="text-[#32D9F0]">{APP_CONFIG.apiBaseUrl}</code>
            {endpointHint ? ` · Route target: ${endpointHint}` : ''}. No synthetic or fabricated
            rainfall metrics are displayed.
          </p>
        </div>
      </div>

      <button
        type="button"
        onClick={onRetry}
        disabled={status === 'checking'}
        className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-[#F4F8FC] hover:border-[#32D9F0]/40 hover:bg-[#32D9F0]/10 disabled:opacity-50 transition-colors cursor-pointer"
      >
        <RefreshCw className={`h-3.5 w-3.5 ${status === 'checking' ? 'animate-spin' : ''}`} />
        Test Connection
      </button>
    </div>
  );
}
