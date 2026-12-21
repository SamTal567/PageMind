import { groupWords } from '../utils/pace'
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

  // Calculate dynamic display duration for a word based on punctuation and length
  const getWordDelay = useCallback((word, baseWpm) => {
    if (!word) return Math.round(60000 / baseWpm)
    const baseMs = 60000 / baseWpm
    const trimmed = word.trim()
    const lastChar = trimmed.slice(-1)

    if (['.', '!', '?'].includes(lastChar)) {
      return Math.round(baseMs * 1.75) // End of sentence pause
    }
    if ([',', ';', ':', '—', '-'].includes(lastChar)) {
      return Math.round(baseMs * 1.35) // Clause pause
    }
    if (trimmed.length > 10) {
      return Math.round(baseMs * 1.2) // Longer word processing
    }
    return Math.round(baseMs)
  }, [])

  // Auto-advance words when playing with dynamic punctuation-aware pacing
  useEffect(() => {
    if (!isPlaying) {
      clearTimeout(intervalRef.current)
      return
    }

    const scheduleNext = () => {
      const { currentWordIndex: idx, words: ws, pause, wpm: currentWpm } = useRsvpStore.getState()
      const group = groupWords(ws,idx,store.phrases)
      if (idx >= ws.length) {
        pause()
        return
      }

      const delay = group.reduce((ms,word)=>ms+getWordDelay(word,currentWpm),0)

      intervalRef.current = setTimeout(() => {
        if(idx+group.length>=ws.length){
          useRsvpStore.getState().setWordIndex(ws.length-1)
          pause()
          return
        }
        useRsvpStore.getState().setWordIndex(idx+group.length)
      }, delay)
    }

    scheduleNext()

    return () => clearTimeout(intervalRef.current)
  }, [isPlaying, wpm, getWordDelay, store.phrases, currentWordIndex])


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

  const currentWord = groupWords(words,currentWordIndex,store.phrases).join(' ')
  const orp = splitWordORP(currentWord)
  const progress = words.length ? currentWordIndex / words.length : 0

  return {
    ...store,
    currentWord,
    orp,
    progress,
    intervalMs: Math.round(60000 / (wpm || 300)),
  }
}

