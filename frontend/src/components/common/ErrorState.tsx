import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Data Feed Unavailable',
  message,
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      className="flex flex-1 flex-col items-center justify-center rounded-xl border border-rose-500/25 bg-rose-500/[0.05] px-6 py-8 text-center"
      role="alert"
    >
      <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-rose-500/30 bg-rose-500/15 text-rose-300">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <h4 className="mt-3 font-[var(--font-display)] text-sm font-semibold text-[#F4F8FC]">
        {title}
      </h4>
      <p className="mt-1 max-w-md text-xs text-[#91A5BA]">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-[#F4F8FC] hover:border-[#32D9F0]/40 hover:bg-[#32D9F0]/10 transition-colors cursor-pointer"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry Request
        </button>
      )}
    </div>
  );
}
