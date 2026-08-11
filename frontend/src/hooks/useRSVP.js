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
   * Standard Spritz ORP index mapping:
   * 0-1 letters: index 0
   * 2-5 letters: index 1
   * 6-9 letters: index 2
   * 10-13 letters: index 3
   * >13 letters: index 4
   */
  const splitWordORP = useCallback((word) => {
    if (!word) return { before: '', orp: '', after: '' }
    const len = word.length
    let pos = 0
    if (len <= 1) pos = 0
    else if (len >= 2 && len <= 5) pos = 1
    else if (len >= 6 && len <= 9) pos = 2
    else if (len >= 10 && len <= 13) pos = 3
    else pos = 4

    if (pos >= len) pos = Math.max(0, len - 1)

    return {
      before: word.slice(0, pos),
      orp: word[pos] ?? '',
      after: word.slice(pos + 1),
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
