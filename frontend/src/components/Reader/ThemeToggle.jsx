import { useTheme } from '../../hooks/useTheme'

const THEMES = [
  { id: 'light', label: 'Light', color: '#FAF9F6', border: '#D8D5CC' },
  { id: 'sepia', label: 'Sepia', color: '#E6D7B8', border: '#C9B99A' },
  { id: 'dark',  label: 'Dark',  color: '#1A1A1A', border: '#3A3A3A' },
]

export default function ThemeToggle() {
  const { theme, setTheme } = useTheme()

  return (
    <div role="group" aria-label="Reading theme" style={{ display: 'flex', gap: '0.375rem' }}>
      {THEMES.map((t) => (
        <button
          key={t.id}
          onClick={() => setTheme(t.id)}
          aria-label={`${t.label} theme`}
          aria-pressed={theme === t.id}
          title={t.label}
          style={{
            width: '20px',
            height: '20px',
            borderRadius: '50%',
            background: t.color,
            border: theme === t.id
              ? '2px solid var(--pm-color-accent)'
              : `1.5px solid ${t.border}`,
            cursor: 'pointer',
            transition: 'border-color var(--pm-transition-fast), transform var(--pm-transition-fast)',
            transform: theme === t.id ? 'scale(1.15)' : 'scale(1)',
            flexShrink: 0,
          }}
        />
      ))}
    </div>
  )
}
