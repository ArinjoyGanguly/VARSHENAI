import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MapPin, Search, X } from 'lucide-react';
import { useDistrictSearch } from '@/hooks/useClimateQueries';
import type { BackendConnectionState } from '@/types/climate';

interface DistrictSearchProps {
  value: string;
  onChange: (value: string) => void;
  backendStatus: BackendConnectionState;
  placeholder?: string;
  className?: string;
}

export function DistrictSearch({
  value,
  onChange,
  backendStatus,
  placeholder = 'Search Indian districts (e.g., Pune, Wayanad)...',
  className = '',
}: DistrictSearchProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  const shouldQuery = backendStatus === 'connected' && value.trim().length >= 2;
  const { data: districts, isLoading } = useDistrictSearch(value.trim(), undefined, shouldQuery);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = value.trim();
    if (!trimmed) return;
    const slug = trimmed.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    setOpen(false);
    navigate(`/district/${encodeURIComponent(slug)}`);
  };

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      <form onSubmit={handleSubmit} className="relative flex items-center">
        <Search className="pointer-events-none absolute left-3 h-4 w-4 text-[#91A5BA]" />
        <input
          type="search"
          value={value}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
          }}
          placeholder={placeholder}
          aria-label="Search districts"
          className="w-full rounded-lg border border-white/10 bg-[#081626]/80 pl-9 pr-8 py-2 text-xs sm:text-sm text-[#F4F8FC] placeholder:text-[#91A5BA]/70 focus:border-[#32D9F0]/50 focus:outline-none focus:ring-1 focus:ring-[#32D9F0]/30 transition-colors"
        />
        {value && (
          <button
            type="button"
            onClick={() => onChange('')}
            className="absolute right-2.5 text-[#91A5BA] hover:text-[#F4F8FC] cursor-pointer"
            aria-label="Clear district search"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </form>

      {open && value.trim().length > 0 && (
        <div className="absolute left-0 right-0 top-full z-50 mt-2 rounded-xl border border-white/10 bg-[#081626]/95 p-2 shadow-2xl backdrop-blur-xl">
          {backendStatus !== 'connected' ? (
            <div className="px-3 py-2.5 text-xs text-[#91A5BA] space-y-2">
              <p>
                District directory search queries <code className="text-[#32D9F0]">GET /districts</code> when the backend is online.
              </p>
              <button
                type="button"
                onClick={() => {
                  const slug = value.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-');
                  setOpen(false);
                  navigate(`/district/${encodeURIComponent(slug)}`);
                }}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#32D9F0]/30 bg-[#32D9F0]/10 px-2.5 py-1 text-[11px] font-medium text-[#32D9F0] hover:bg-[#32D9F0]/20 cursor-pointer"
              >
                <MapPin className="h-3 w-3" />
                Inspect route /district/{value.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-')}
              </button>
            </div>
          ) : isLoading ? (
            <div className="px-3 py-2.5 text-xs text-[#91A5BA]">Searching districts...</div>
          ) : districts && districts.length > 0 ? (
            <ul className="max-h-60 overflow-y-auto divide-y divide-white/5">
              {districts.map((d) => (
                <li key={d.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setOpen(false);
                      navigate(`/district/${encodeURIComponent(d.id)}`);
                    }}
                    className="w-full flex items-center justify-between px-3 py-2 text-left text-xs hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
                  >
                    <span className="font-medium text-[#F4F8FC]">{d.name}</span>
                    <span className="text-[#91A5BA]">{d.state}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <div className="px-3 py-2.5 text-xs text-[#91A5BA]">
              No matching districts returned for &ldquo;{value}&rdquo;.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
