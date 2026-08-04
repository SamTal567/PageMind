import { useEffect } from 'react'
import { useReaderStore } from '../store'

/**
 * Manages the reading theme (light / dark / sepia).
 * Injects the data-theme attribute on <html> and persists preference.
 * Also syncs font size, line height, and font family as CSS vars.
 */
export function useTheme() {
  const theme = useReaderStore((s) => s.theme)
  const setTheme = useReaderStore((s) => s.setTheme)
  const fontSize = useReaderStore((s) => s.fontSize)
  const lineHeight = useReaderStore((s) => s.lineHeight)
  const fontFamily = useReaderStore((s) => s.fontFamily)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  useEffect(() => {
    const root = document.documentElement.style
    root.setProperty('--pm-font-size-base', `${fontSize}px`)
    root.setProperty('--pm-line-height-body', String(lineHeight))
    root.setProperty(
      '--pm-font-body',
      fontFamily === 'sans'
        ? "system-ui, -apple-system, 'Segoe UI', sans-serif"
        : "'Lora', Georgia, 'Times New Roman', serif"
    )
  }, [fontSize, lineHeight, fontFamily])

  const cycleTheme = () => {
    const order = ['light', 'sepia', 'dark']
    const next = order[(order.indexOf(theme) + 1) % order.length]
    setTheme(next)
  }

  return { theme, setTheme, cycleTheme }
}
