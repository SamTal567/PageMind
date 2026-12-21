import Practice from './Practice'
import { useEffect, useCallback } from 'react'
import { useRsvpStore } from '../../store'
import { useRSVP } from '../../hooks/useRSVP'
import styles from './RSVP.module.css'

export default function RSVP() {
  const { isOverlayOpen, closeOverlay } = useRsvpStore()
  const {
    currentWord, orp, wpm, setWpm, isPlaying, play, pause, reset,
    progress, words, currentWordIndex, stepForward, stepBack,
  } = useRSVP()

  // Keyboard shortcuts
  const onKeyDown = useCallback((e) => {
    if (!isOverlayOpen || (e.code!=='Escape' && e.target.closest('textarea,input,button'))) return
    switch (e.code) {
      case 'Space':
        e.preventDefault()
        isPlaying ? pause() : play()
        break
      case 'Escape':
        closeOverlay()
        break
      case 'ArrowRight':
        e.preventDefault()
        stepForward()
        break
      case 'ArrowLeft':
        e.preventDefault()
        stepBack()
        break
    }
  }, [isOverlayOpen, isPlaying, play, pause, closeOverlay, stepForward, stepBack])

  useEffect(() => {
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onKeyDown])

  if (!isOverlayOpen) return null

  return (
    <div
      className={styles.overlay}
      role="dialog"
      aria-modal="true"
      aria-label="RSVP reader"
    >
      <div className={styles.card}>
        {/* Word display with ORP guide line — Click/tap anywhere on card to toggle play/pause */}
        <div
          className={styles.wordWrap}
          onClick={isPlaying ? pause : play}
          title={isPlaying ? "Click to Pause" : "Click to Play"}
          style={{ cursor: 'pointer', userSelect: 'none' }}
        >
          {currentWord.includes(' ') ? <strong style={{fontSize:'clamp(20px,4vw,34px)'}}>{currentWord}</strong> : <>
          <div className={styles.orpGuide} aria-hidden="true" />
          <div className={styles.wordDisplay} aria-live="polite" aria-atomic="true">
            <div className={styles.leftCol}>
              <span className={styles.wordBefore}>{orp.before}</span>
            </div>
            <span className={styles.wordOrp}>{orp.orp}</span>
            <div className={styles.rightCol}>
              <span className={styles.wordAfter}>{orp.after}</span>
            </div>
          </div></>}
        </div>
        <Practice/>

        {/* Word counter */}
        <span className={styles.wordCounter}>
          word {currentWordIndex + 1} / {words.length.toLocaleString()}
        </span>

        {/* Progress bar */}
        <div
          className={styles.progressBar}
          role="progressbar"
          aria-valuenow={Math.round(progress * 100)}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div className={styles.progressFill} style={{ width: `${progress * 100}%` }} />
        </div>

        {/* Controls */}
        <div className={styles.controls}>
          <button onClick={reset} aria-label="Reset" title="Reset">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
              <polyline points="4 8 1 5 4 2"/><path d="M1 5h10a6 6 0 11-1.5 11.5"/>
            </svg>
          </button>
          <button onClick={stepBack} aria-label="Previous word" title="Previous word (←)">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="11 4 6 9 11 14"/>
            </svg>
          </button>
          <button
            className={styles.playBtn}
            onClick={isPlaying ? pause : play}
            aria-label={isPlaying ? 'Pause' : 'Play'}
            title={isPlaying ? 'Pause (Space)' : 'Play (Space)'}
          >
            {isPlaying ? (
              <svg width="22" height="22" viewBox="0 0 22 22" fill="currentColor">
                <rect x="5" y="3" width="4" height="16" rx="1"/><rect x="13" y="3" width="4" height="16" rx="1"/>
              </svg>
            ) : (
              <svg width="22" height="22" viewBox="0 0 22 22" fill="currentColor">
                <path d="M6 3.5v15l12-7.5z"/>
              </svg>
            )}
          </button>
          <button onClick={stepForward} aria-label="Next word" title="Next word (→)">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="7 4 12 9 7 14"/>
            </svg>
          </button>
          <button onClick={closeOverlay} aria-label="Close RSVP" title="Close (Esc)">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
              <line x1="5" y1="5" x2="13" y2="13"/><line x1="13" y1="5" x2="5" y2="13"/>
            </svg>
          </button>
        </div>

        {/* WPM slider */}
        <div className={styles.wpmControl}>
          <label htmlFor="rsvp-wpm" className={styles.wpmLabel}>
            {wpm} WPM
          </label>
          <input
            id="rsvp-wpm"
            type="range"
            min={100}
            max={800}
            step={5}
            value={wpm}
            onChange={(e) => setWpm(Number(e.target.value))}
            className={styles.wpmSlider}
          />
        </div>

        {/* Keyboard hint */}
        <div className={styles.keyHint} aria-hidden="true">
          <span>Space</span> play/pause
          <span>← →</span> step
          <span>Esc</span> close
        </div>
      </div>
    </div>
  )
}
