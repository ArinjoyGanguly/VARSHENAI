import { useId } from 'react';

interface VarshaaiLogoProps {
  size?: 'sm' | 'md' | 'lg';
  showTagline?: boolean;
  className?: string;
}

export function VarshaaiLogo({ size = 'md', showTagline = false, className = '' }: VarshaaiLogoProps) {
  const uid = useId().replace(/:/g, '');
  const gradId = `varsha-grad-${uid}`;
  const atmosId = `varsha-atmos-${uid}`;

  const iconDims = size === 'sm' ? 'h-8 w-8' : size === 'lg' ? 'h-12 w-12' : 'h-9 w-9';
  const titleSize = size === 'sm' ? 'text-base' : size === 'lg' ? 'text-2xl' : 'text-lg';

  return (
    <div className={`inline-flex items-center gap-3 select-none ${className}`}>
      <div className={`relative shrink-0 ${iconDims}`}>
        <svg viewBox="0 0 48 48" fill="none" className="h-full w-full" aria-hidden="true">
          <defs>
            <linearGradient id={gradId} x1="8" y1="6" x2="40" y2="42" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#32D9F0" />
              <stop offset="55%" stopColor="#437CFF" />
              <stop offset="100%" stopColor="#20D6A0" />
            </linearGradient>
            <linearGradient id={atmosId} x1="6" y1="10" x2="42" y2="28" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#32D9F0" stopOpacity="0.65" />
              <stop offset="100%" stopColor="#20D6A0" stopOpacity="0.2" />
            </linearGradient>
          </defs>

          {/* Subtle glass container */}
          <rect
            x="2"
            y="2"
            width="44"
            height="44"
            rx="12"
            fill="#081626"
            fillOpacity="0.88"
            stroke="#F4F8FC"
            strokeOpacity="0.12"
            strokeWidth="1.2"
          />

          {/* Atmospheric cloud / monsoon front arc */}
          <path
            d="M10 21.5C12.2 14.5 18 10.5 24 10.5C30 10.5 35.8 14.5 38 21.5"
            stroke={`url(#${atmosId})`}
            strokeWidth="1.5"
            strokeLinecap="round"
          />
          <path
            d="M13.5 23.5C15.4 18.2 19.4 15.2 24 15.2C28.6 15.2 32.6 18.2 34.5 23.5"
            stroke="#32D9F0"
            strokeOpacity="0.28"
            strokeWidth="1"
            strokeDasharray="2 2.5"
            strokeLinecap="round"
          />

          {/* Rainfall droplet framing a subtle Indian peninsular silhouette */}
          <path
            d="M24 12.5C24 12.5 34.5 23.2 34.5 30.2C34.5 36 29.8 40.5 24 40.5C18.2 40.5 13.5 36 13.5 30.2C13.5 23.2 24 12.5 24 12.5Z"
            fill={`url(#${gradId})`}
            fillOpacity="0.16"
            stroke={`url(#${gradId})`}
            strokeWidth="1.8"
            strokeLinejoin="round"
          />

          {/* Subtle stylized Indian subcontinent peninsula + Himalayan crest geometry */}
          <path
            d="M21 21.5L24 18.5L27 21.5L29.5 24.5L26.8 29.2L24 36.8L21.2 29.2L18.5 24.5L21 21.5Z"
            stroke="#F4F8FC"
            strokeOpacity="0.9"
            strokeWidth="1.35"
            strokeLinejoin="round"
            fill="#32D9F0"
            fillOpacity="0.12"
          />

          {/* Rainfall micro-droplets */}
          <circle cx="24" cy="26.5" r="1.7" fill="#20D6A0" />
          <circle cx="15" cy="15" r="1.1" fill="#32D9F0" fillOpacity="0.7" />
          <circle cx="33" cy="15" r="1.1" fill="#20D6A0" fillOpacity="0.7" />
        </svg>
      </div>

      <div className="flex flex-col leading-none">
        <div className="flex items-center gap-1.5">
          <span
            className={`font-[var(--font-display)] font-semibold tracking-[0.08em] text-[#F4F8FC] ${titleSize}`}
          >
            VARSHAAI
          </span>
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#32D9F0] shadow-[0_0_8px_#32D9F0]" />
        </div>
        {showTagline && (
          <span className="mt-1 text-[10px] font-medium tracking-[0.14em] uppercase text-[#91A5BA]">
            Climate Risk &amp; Rainfall AI
          </span>
        )}
      </div>
    </div>
  );
}
