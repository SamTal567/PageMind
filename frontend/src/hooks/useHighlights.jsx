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
  if (!highlights || highlights.length === 0 || !text) return [text]

  // Collect all highlight instances with character spans
  const matches = []
  for (const h of highlights) {
    const ht = h.selected_text
    if (!ht) continue
    let startIdx = 0
    while (startIdx < text.length) {
      const idx = text.indexOf(ht, startIdx)
      if (idx === -1) break
      matches.push({
        id: h.id,
        start: idx,
        end: idx + ht.length,
        color: h.color || 'yellow',
        note: h.note || null,
      })
      startIdx = idx + ht.length
    }
  }

  if (matches.length === 0) return [text]

  // Sort by start position; shorter/inner highlights take precedence on tie
  matches.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start))

  const merged = [matches[0]]
  for (let i = 1; i < matches.length; i++) {
    const prev = merged[merged.length - 1]
    const cur = matches[i]
    if (cur.start < prev.end) {
      // If current is inside previous with a different color, retain the later span
      if (cur.color !== prev.color) {
        merged.push(cur)
      } else {
        prev.end = Math.max(prev.end, cur.end)
      }
    } else {
      merged.push(cur)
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
        key={`hl-${m.id || m.start}-${m.color}`}
        title={m.note ? `Note: ${m.note}` : `${m.color} highlight`}
        style={{
          background: colorVar,
          borderRadius: '2px',
          padding: '0 2px',
          color: 'inherit',
          cursor: m.note ? 'help' : 'text',
        }}
      >
        {text.slice(Math.max(cursor, m.start), m.end)}
      </mark>
    )
    cursor = Math.max(cursor, m.end)
  }
  if (cursor < text.length) {
    result.push(text.slice(cursor))
  }

  return result
}
