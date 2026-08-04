import { useReaderStore } from '../../store'
import { useTheme } from '../../hooks/useTheme'
import styles from './Reader.module.css'

const LINE_HEIGHT_OPTIONS = [
  { label: 'Compact', value: 1.5 },
  { label: 'Normal', value: 1.8 },
  { label: 'Relaxed', value: 2.1 },
]

const THEMES = [
  { id: 'light', label: 'Light', bg: '#FAF9F6', text: '#1A1917' },
  { id: 'sepia', label: 'Sepia', bg: '#F5ECD7', text: '#2C2418' },
  { id: 'dark',  label: 'Dark',  bg: '#0F0F0F', text: '#E8E5DC' },
]

export default function DisplaySettings({ isOpen, onClose }) {
  const fontSize = useReaderStore((s) => s.fontSize)
  const setFontSize = useReaderStore((s) => s.setFontSize)
  const lineHeight = useReaderStore((s) => s.lineHeight)
  const setLineHeight = useReaderStore((s) => s.setLineHeight)
  const fontFamily = useReaderStore((s) => s.fontFamily)
  const setFontFamily = useReaderStore((s) => s.setFontFamily)
  const readingMode = useReaderStore((s) => s.readingMode)
  const setReadingMode = useReaderStore((s) => s.setReadingMode)
  const { theme, setTheme } = useTheme()

  if (!isOpen) return null

  return (
    <>
      <div className={styles.settingsBackdrop} onClick={onClose} aria-hidden="true" />
      <div
        className={styles.settingsPanel}
        role="dialog"
        aria-label="Display settings"
        aria-modal="true"
      >
        {/* Font size */}
        <div className={styles.settingsRow}>
          <label className={styles.settingsLabel} htmlFor="ds-font-size">
            Font size
          </label>
          <div className={styles.settingsSliderWrap}>
            <span className={styles.settingsSliderMark} style={{ fontSize: '12px' }}>A</span>
            <input
              id="ds-font-size"
              type="range"
              min={14}
              max={24}
              step={1}
              value={fontSize}
              onChange={(e) => setFontSize(Number(e.target.value))}
              className={styles.settingsSlider}
            />
            <span className={styles.settingsSliderMark} style={{ fontSize: '20px' }}>A</span>
            <span className={styles.settingsValue}>{fontSize}px</span>
          </div>
        </div>

        {/* Line spacing */}
        <div className={styles.settingsRow}>
          <label className={styles.settingsLabel}>Line spacing</label>
          <div className={styles.settingsOptions}>
            {LINE_HEIGHT_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                className={`${styles.settingsOption} ${lineHeight === opt.value ? styles.settingsOptionActive : ''}`}
                onClick={() => setLineHeight(opt.value)}
                aria-pressed={lineHeight === opt.value}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Theme */}
        <div className={styles.settingsRow}>
          <label className={styles.settingsLabel}>Theme</label>
          <div className={styles.settingsOptions}>
            {THEMES.map((t) => (
              <button
                key={t.id}
                className={`${styles.settingsThemePill} ${theme === t.id ? styles.settingsThemePillActive : ''}`}
                onClick={() => setTheme(t.id)}
                aria-pressed={theme === t.id}
                style={{ background: t.bg, color: t.text }}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {/* Font family */}
        <div className={styles.settingsRow}>
          <label className={styles.settingsLabel}>Font</label>
          <div className={styles.settingsOptions}>
            <button
              className={`${styles.settingsOption} ${fontFamily === 'serif' ? styles.settingsOptionActive : ''}`}
              onClick={() => setFontFamily('serif')}
              aria-pressed={fontFamily === 'serif'}
              style={{ fontFamily: "'Lora', serif" }}
            >
              Serif
            </button>
            <button
              className={`${styles.settingsOption} ${fontFamily === 'sans' ? styles.settingsOptionActive : ''}`}
              onClick={() => setFontFamily('sans')}
              aria-pressed={fontFamily === 'sans'}
              style={{ fontFamily: "system-ui, sans-serif" }}
            >
              Sans
            </button>
          </div>
        </div>

        {/* Reading mode */}
        <div className={styles.settingsRow}>
          <label className={styles.settingsLabel}>Reading mode</label>
          <div className={styles.settingsOptions}>
            <button
              className={`${styles.settingsOption} ${readingMode === 'scroll' ? styles.settingsOptionActive : ''}`}
              onClick={() => setReadingMode('scroll')}
              aria-pressed={readingMode === 'scroll'}
            >
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" style={{ marginRight: 4, verticalAlign: -2 }}>
                <line x1="2" y1="3" x2="12" y2="3"/><line x1="2" y1="7" x2="12" y2="7"/><line x1="2" y1="11" x2="9" y2="11"/>
              </svg>
              Scroll
            </button>
            <button
              className={`${styles.settingsOption} ${readingMode === 'paged' ? styles.settingsOptionActive : ''}`}
              onClick={() => setReadingMode('paged')}
              aria-pressed={readingMode === 'paged'}
            >
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" style={{ marginRight: 4, verticalAlign: -2 }}>
                <rect x="1" y="1" width="12" height="12" rx="1.5"/><line x1="7" y1="1" x2="7" y2="13"/>
              </svg>
              Pages
            </button>
          </div>
        </div>
      </div>
    </>
  )
}
