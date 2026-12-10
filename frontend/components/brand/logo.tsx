export function Logo({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <path
        d="M16 2.5 5 7.2v8.4c0 6.4 4.4 11.4 11 13.9 6.6-2.5 11-7.5 11-13.9V7.2L16 2.5Z"
        fill="currentColor"
      />
      <path d="M10 13.2h12M10 16.6h12M10 20h8" stroke="#F8FAFC" strokeWidth="1.4" strokeLinecap="round" />
    </svg>
  )
}
