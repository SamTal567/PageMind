/**
 * PageMind loading spinner.
 * Always includes an accessible sr-only label.
 */
export default function Spinner({ size = 32, label = 'Loading…' }) {
  return (
    <span
      role="status"
      aria-label={label}
      style={{
        display: 'inline-block',
        width: size,
        height: size,
        border: '2px solid var(--pm-color-border)',
        borderTopColor: 'var(--pm-color-accent)',
        borderRadius: '50%',
        animation: 'pm-spin 0.8s linear infinite',
      }}
    >
      <style>{`
        @keyframes pm-spin { to { transform: rotate(360deg); } }
        @media (prefers-reduced-motion: reduce) {
          [role=status] { animation: none; border-top-color: var(--pm-color-border); }
        }
      `}</style>
    </span>
  )
}
