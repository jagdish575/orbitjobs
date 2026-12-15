/** JobOrbit mark: a filled core with one tilted orbit and a satellite. */
export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <circle cx="16" cy="16" r="6" fill="#2563FF" />
      <ellipse cx="16" cy="16" rx="13.5" ry="6.5" fill="none" stroke="currentColor" strokeWidth="1.8" transform="rotate(-28 16 16)" />
      <circle cx="27.3" cy="10" r="2.6" fill="#7C5CFF" />
    </svg>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-[-0.02em] ${className ?? ""}`}>
      <Mark />
      <span className="text-[17px]">JobOrbit<span className="ms-1 font-medium text-electric">AI</span></span>
    </span>
  );
}
