interface LoadingSkeletonProps {
  lines?: number;
  heightClass?: string;
  className?: string;
}

export function LoadingSkeleton({
  lines = 3,
  heightClass = 'h-4',
  className = '',
}: LoadingSkeletonProps) {
  return (
    <div className={`space-y-3 animate-pulse ${className}`} aria-busy="true" aria-label="Loading">
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className={`rounded-lg bg-white/[0.07] ${heightClass}`}
          style={{ width: idx === lines - 1 ? '72%' : '100%' }}
        />
      ))}
    </div>
  );
}
