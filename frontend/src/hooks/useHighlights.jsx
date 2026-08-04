import { useState, useEffect, useCallback } from 'react'
import { listHighlights } from '../api/highlights'

/**
 * Fetches saved highlights for a chapter and provides a function
 * to wrap paragraph text with highlight <mark> spans.
 */
export function useHighlights(bookId, chapterNum) {
  const [highlights, setHighlights] = useState([])
  const [refreshToken, setRefreshToken] = useState(0)

  useEffect(() => {
    if (!bookId || !chapterNum) return
    listHighlights(bookId, chapterNum)
      .then(setHighlights)
      .catch(() => setHighlights([]))
  }, [bookId, chapterNum, refreshToken])

  const refresh = useCallback(() => setRefreshToken((t) => t + 1), [])

  return { highlights, refresh }
}

/**
 * Given a paragraph string and an array of highlight objects,
 * returns an array of React elements with <mark> tags for matching text.
 */
export function applyHighlights(text, highlights) {
  if (!highlights || highlights.length === 0) return [text]

  // Collect all highlight texts that appear in this paragraph
  const matches = []
  for (const h of highlights) {
    const ht = h.selected_text
    if (!ht) continue
    let startIdx = 0
    // Find all occurrences of this highlight in the paragraph
    while (startIdx < text.length) {
      const idx = text.indexOf(ht, startIdx)
      if (idx === -1) break
      matches.push({ start: idx, end: idx + ht.length, color: h.color || 'yellow' })
      startIdx = idx + ht.length
    }
  }

  if (matches.length === 0) return [text]

  // Sort by start position, merge overlapping
  matches.sort((a, b) => a.start - b.start)
  const merged = [matches[0]]
  for (let i = 1; i < matches.length; i++) {
    const prev = merged[merged.length - 1]
    if (matches[i].start <= prev.end) {
      prev.end = Math.max(prev.end, matches[i].end)
    } else {
      merged.push(matches[i])
    }
  }

  // Build element array with <mark> tags
  const result = []
  let cursor = 0
  for (const m of merged) {
    if (cursor < m.start) {
      result.push(text.slice(cursor, m.start))
    }
    const colorVar = `var(--pm-color-highlight-${m.color})`
    result.push(
      <mark
        key={`hl-${m.start}`}
        style={{ background: colorVar, borderRadius: '2px', padding: '0 1px' }}
      >
        {text.slice(m.start, m.end)}
      </mark>
    )
    cursor = m.end
  }
  if (cursor < text.length) {
    result.push(text.slice(cursor))
  }

  return result
}
