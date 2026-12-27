import { INDIA_EARTH_OBSERVATION_POINTS } from '@/utils/constants';

interface StaticEarthFallbackProps {
  reason?: string;
}

export function StaticEarthFallback({ reason }: StaticEarthFallbackProps) {
  return (
    <div className="relative flex h-full w-full items-center justify-center overflow-hidden rounded-2xl border border-white/10 bg-[#050914]/90 p-6">
      {/* Atmospheric radial glow */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'radial-gradient(circle at 50% 48%, rgba(50,217,240,0.16) 0%, rgba(67,124,255,0.09) 38%, transparent 70%)',
        }}
      />

      <div className="relative flex flex-col items-center text-center max-w-sm">
        <svg viewBox="0 0 260 260" className="h-56 w-56 sm:h-64 sm:w-64" aria-hidden="true">
          <defs>
            <radialGradient id="fallback-sphere" cx="38%" cy="35%" r="65%">
              <stop offset="0%" stopColor="#1B3A5C" />
              <stop offset="55%" stopColor="#081626" />
              <stop offset="100%" stopColor="#040812" />
            </radialGradient>
            <linearGradient id="fallback-rim" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#32D9F0" stopOpacity="0.8" />
              <stop offset="50%" stopColor="#437CFF" stopOpacity="0.45" />
              <stop offset="100%" stopColor="#20D6A0" stopOpacity="0.7" />
            </linearGradient>
          </defs>

          {/* Outer atmospheric rim */}
          <circle
            cx="130"
            cy="130"
            r="102"
            fill="none"
            stroke="url(#fallback-rim)"
            strokeWidth="2"
            strokeOpacity="0.55"
          />
          <circle cx="130" cy="130" r="92" fill="url(#fallback-sphere)" stroke="#32D9F0" strokeOpacity="0.25" />

          {/* Latitude / longitude grid lines */}
          <ellipse cx="130" cy="130" rx="92" ry="30" fill="none" stroke="#91A5BA" strokeOpacity="0.14" />
          <ellipse cx="130" cy="130" rx="92" ry="62" fill="none" stroke="#91A5BA" strokeOpacity="0.12" />
          <ellipse cx="130" cy="130" rx="34" ry="92" fill="none" stroke="#91A5BA" strokeOpacity="0.14" />

          {/* Stylized Indian subcontinent silhouette */}
          <path
            d="M115 92 L134 84 L152 96 L160 112 L145 128 L131 164 L117 132 L106 112 Z"
            fill="#20D6A0"
            fillOpacity="0.16"
            stroke="#32D9F0"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />

          {/* Orbital arc */}
          <ellipse
            cx="130"
            cy="130"
            rx="116"
            ry="40"
            transform="rotate(-18 130 130)"
            fill="none"
            stroke="#32D9F0"
            strokeOpacity="0.3"
            strokeDasharray="4 4"
          />

          {/* Observation nodes */}
          <circle cx="118" cy="126" r="3" fill="#32D9F0" />
          <circle cx="129" cy="100" r="3" fill="#437CFF" />
          <circle cx="130" cy="144" r="3" fill="#20D6A0" />
          <circle cx="147" cy="116" r="3" fill="#32D9F0" />
        </svg>

        <div className="mt-2 inline-flex items-center gap-2 rounded-full border border-[#32D9F0]/25 bg-[#32D9F0]/10 px-3 py-1 text-[11px] font-medium text-[#32D9F0]">
          2D Atmospheric Globe View
        </div>
        <p className="mt-2 text-xs text-[#91A5BA]">
          {reason ?? 'Interactive 3D Earth automatically switches to a lightweight view on unsupported devices.'}
        </p>
        <div className="mt-3 flex flex-wrap justify-center gap-1.5">
          {INDIA_EARTH_OBSERVATION_POINTS.slice(0, 4).map((pt) => (
            <span
              key={pt.id}
              className="rounded-md border border-white/10 bg-white/[0.03] px-2 py-0.5 text-[10px] text-[#91A5BA]"
            >
              {pt.label}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
