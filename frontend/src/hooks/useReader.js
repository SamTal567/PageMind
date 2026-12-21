import { useCallback, useEffect, useRef } from 'react'
import { useReaderStore, useBookStore } from '../store'

/**
 * Tracks scroll position and chapter progress for the reader view.
 * Saves progress back to the book store periodically.
 */
export function useReader(bookId) {
  const containerRef = useRef(null)
  const saveTimerRef = useRef(null)

  const currentChapter = useReaderStore((s) => s.currentChapter)
  const setScrollPosition = useReaderStore((s) => s.setScrollPosition)
  const updateBookProgress = useBookStore((s) => s.updateBookProgress)

  // Count focused time on this device. Pause after two minutes without interaction.
  useEffect(() => {
    if (!bookId) return
    const key = 'pm_seconds_' + bookId
    let lastAction = Date.now()
    const resume = () => { lastAction = Date.now() }
    const events = ['pointerdown','keydown','scroll','focus']
    events.forEach(name => window.addEventListener(name, resume, true))
    const timer = setInterval(() => {
      if (document.hidden || !document.hasFocus() || Date.now() - lastAction > 120000) return
      localStorage.setItem(key, String(Number(localStorage.getItem(key) || 0) + 10))
    }, 10000)
    return () => {
      clearInterval(timer)
      events.forEach(name => window.removeEventListener(name, resume, true))
    }
  }, [bookId])

  const handleScroll = useCallback(() => {
    if (!containerRef.current) return
    const pos = containerRef.current.scrollTop
    setScrollPosition(pos)

    // Debounced progress save
    clearTimeout(saveTimerRef.current)
    saveTimerRef.current = setTimeout(() => {
      if (bookId) {
        updateBookProgress(bookId, currentChapter, pos)
      }
    }, 1500)
  }, [bookId, currentChapter, setScrollPosition, updateBookProgress])

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    el.addEventListener('scroll', handleScroll, { passive: true })
    return () => {
      el.removeEventListener('scroll', handleScroll)
      clearTimeout(saveTimerRef.current)
    }
  }, [handleScroll])

  const scrollToTop = useCallback(() => {
    containerRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  return { containerRef, scrollToTop }
}
