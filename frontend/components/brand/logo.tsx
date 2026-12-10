export function Logo({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <path
        fill="#2563EB"
        d="M16 1.8 4.2 6.8v9.2c0 6.9 4.8 12.4 11.8 14.9 7-2.5 11.8-8 11.8-14.9V6.8L16 1.8Z"
      />
      <path fill="#1D4ED8" d="M16 4.6 8.2 8.1v7.4c0 4.8 3.2 8.6 7.8 10.5V4.6Z" opacity="0.45" />
      <path
        d="M10.4 13h11.2M10.4 16.4h11.2M10.4 19.8h7"
        stroke="#F8FAFC"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  )
}
