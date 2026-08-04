import { useEffect, useRef, useCallback } from 'react'
import { useRsvpStore } from '../store'

/**
 * Controls the RSVP word-flashing engine.
 * ORP (Optimal Recognition Point) is the letter at ~30% of the word — highlighted in accent color.
 */
export function useRSVP() {
  const store = useRsvpStore()
  const intervalRef = useRef(null)

  const { wpm, isPlaying, currentWordIndex, words } = store

  const intervalMs = Math.round(60000 / wpm)

  // Auto-advance words when playing
  useEffect(() => {
    if (!isPlaying) {
      clearInterval(intervalRef.current)
      return
    }
    intervalRef.current = setInterval(() => {
      const { currentWordIndex: idx, words: ws, pause } = useRsvpStore.getState()
      if (idx >= ws.length - 1) {
        pause()
        return
      }
      useRsvpStore.getState().stepForward()
    }, intervalMs)

    return () => clearInterval(intervalRef.current)
  }, [isPlaying, intervalMs])

  /**
   * Split a word into [before, orp, after] for ORP rendering.
   * ORP letter sits at Math.floor(word.length * 0.3) clamped to [0, len-1].
   */
  const splitWordORP = useCallback((word) => {
    if (!word) return { before: '', orp: '', after: '' }
    const clean = word.replace(/[.,!?;:'"()]/g, '')
    const pos = Math.max(0, Math.floor(clean.length * 0.3))
    return {
      before: clean.slice(0, pos),
      orp: clean[pos] ?? '',
      after: clean.slice(pos + 1),
    }
  }, [])

  const currentWord = words[currentWordIndex] ?? ''
  const orp = splitWordORP(currentWord)
  const progress = words.length ? currentWordIndex / words.length : 0

  return {
    ...store,
    currentWord,
    orp,
    progress,
    intervalMs,
  }
}
