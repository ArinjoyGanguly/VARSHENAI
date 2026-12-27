import React, { Component, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Pause, Play, RotateCcw } from 'lucide-react';
import { EarthCanvas } from '@/components/three/EarthCanvas';
import { StaticEarthFallback } from '@/components/three/StaticEarthFallback';

interface ErrorBoundaryState {
  hasError: boolean;
}

class EarthErrorBoundary extends Component<{ children: React.ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <StaticEarthFallback reason="WebGL rendering is unavailable on this device." />
      );
    }
    return this.props.children;
  }
}

function checkWebGLSupport(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl2') || canvas.getContext('webgl'))
    );
  } catch {
    return false;
  }
}

export function HeroEarthExperience() {
  const navigate = useNavigate();
  const [webglSupported, setWebglSupported] = useState<boolean>(true);
  const [isMobile, setIsMobile] = useState<boolean>(false);
  const [isPaused, setIsPaused] = useState<boolean>(false);
  const [resetKey, setResetKey] = useState<number>(0);

  useEffect(() => {
    setWebglSupported(checkWebGLSupport());
    const mediaQuery = window.matchMedia('(max-width: 768px)');
    const updateMobile = () => setIsMobile(mediaQuery.matches);
    updateMobile();
    mediaQuery.addEventListener('change', updateMobile);
    return () => mediaQuery.removeEventListener('change', updateMobile);
  }, []);

  return (
    <div className="relative h-[420px] sm:h-[500px] lg:h-[560px] w-full">
      <div
        className="pointer-events-none absolute inset-6 rounded-full opacity-45 blur-3xl"
        style={{
          background:
            'radial-gradient(circle, rgba(50,217,240,0.16) 0%, rgba(67,124,255,0.08) 45%, transparent 72%)',
        }}
      />

      {!webglSupported ? (
        <StaticEarthFallback />
      ) : (
        <EarthErrorBoundary>
          <EarthCanvas
            key={resetKey}
            isMobile={isMobile}
            isPaused={isPaused}
            onIndiaClick={() => navigate('/dashboard/map')}
          />
        </EarthErrorBoundary>
      )}

      {webglSupported && (
        <div className="pointer-events-auto absolute right-3 top-3 flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setIsPaused((p) => !p)}
            className="glass-surface rounded-lg p-2 text-[#91A5BA] hover:text-[#32D9F0] transition-colors cursor-pointer"
            title={isPaused ? 'Resume rotation' : 'Pause rotation'}
            aria-label={isPaused ? 'Resume rotation' : 'Pause rotation'}
          >
            {isPaused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setResetKey((k) => k + 1)}
            className="glass-surface rounded-lg p-2 text-[#91A5BA] hover:text-[#32D9F0] transition-colors cursor-pointer"
            title="Reset globe view"
            aria-label="Reset globe view"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}
