import { Link } from 'react-router-dom';
import { ArrowLeft, Compass } from 'lucide-react';

export function NotFoundPage() {
  return (
    <div className="min-h-screen bg-[#050914] text-[#F4F8FC] flex items-center justify-center p-6">
      <div className="glass-surface max-w-md w-full rounded-2xl p-8 text-center space-y-4">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-[#32D9F0]/30 bg-[#32D9F0]/10 text-[#32D9F0]">
          <Compass className="h-6 w-6" />
        </div>
        <h1 className="font-[var(--font-display)] text-2xl font-semibold">Route Not Found</h1>
        <p className="text-sm text-[#91A5BA]">
          The requested VARSHAAI route does not exist. Return to the landing experience or open
          the climate intelligence dashboard.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-4 py-2 text-xs font-medium text-[#F4F8FC] hover:border-[#32D9F0]/40"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Home
          </Link>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#32D9F0] px-4 py-2 text-xs font-semibold text-[#050914]"
          >
            Launch Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
