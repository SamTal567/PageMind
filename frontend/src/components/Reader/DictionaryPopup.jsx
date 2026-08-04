import { useEffect, useCallback, useState, useRef } from 'react'
import { useUiStore } from '../../store'
import styles from './DictionaryPopup.module.css'

/**
 * Dictionary card that floats near the selected word.
 * Shows word, part of speech, definition, book sentence, and examples.
 * Positioned above or below the selection point depending on available space.
 */
export default function DictionaryPopup() {
  const activeModal = useUiStore((s) => s.activeModal)
  const modalPayload = useUiStore((s) => s.modalPayload)
  const closeModal = useUiStore((s) => s.closeModal)
  const cardRef = useRef(null)
  const [pos, setPos] = useState({ top: 0, left: 0, placement: 'above' })

  const onKeyDown = useCallback(
    (e) => { if (e.key === 'Escape') closeModal() },
    [closeModal]
  )

  useEffect(() => {
    if (activeModal === 'dictionary') {
      document.addEventListener('keydown', onKeyDown)
      return () => document.removeEventListener('keydown', onKeyDown)
    }
  }, [activeModal, onKeyDown])

  // Position the card near the selection coordinates
  useEffect(() => {
    if (activeModal !== 'dictionary' || !modalPayload) return

    const x = modalPayload.x ?? window.innerWidth / 2
    const y = modalPayload.y ?? 200
    const cardWidth = 360
    const margin = 12

    // Clamp horizontal
    let left = Math.max(margin, Math.min(x - cardWidth / 2, window.innerWidth - cardWidth - margin))

    // Prefer above the word; if no room, go below
    const spaceAbove = y - margin
    if (spaceAbove > 220) {
      setPos({ top: y - margin, left, placement: 'above' })
    } else {
      setPos({ top: y + 28, left, placement: 'below' })
    }
  }, [activeModal, modalPayload])

  if (activeModal !== 'dictionary') return null

  const { word, definition, partOfSpeech, examples, bookSentence } = modalPayload || {}

  return (
    <>
      <div className={styles.backdrop} onClick={closeModal} aria-hidden="true" />
      <div
        ref={cardRef}
        role="dialog"
        aria-modal="true"
        aria-label={`Definition of ${word}`}
        className={`${styles.card} ${pos.placement === 'above' ? styles.cardAbove : styles.cardBelow}`}
        style={{ top: `${pos.top}px`, left: `${pos.left}px` }}
      >
        <header className={styles.header}>
          <div className={styles.headerLeft}>
            <h2 className={styles.word}>{word}</h2>
            {partOfSpeech && (
              <span className={styles.pos}>{partOfSpeech}</span>
            )}
          </div>
          <button
            className={styles.closeBtn}
            onClick={closeModal}
            aria-label="Close dictionary"
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
              <line x1="4" y1="4" x2="12" y2="12" />
              <line x1="12" y1="4" x2="4" y2="12" />
            </svg>
          </button>
        </header>

        <div className={styles.body}>
          {definition && (
            <p className={styles.definition}>{definition}</p>
          )}

          {bookSentence && (
            <blockquote className={styles.sentence}>
              <span className={styles.sentenceLabel}>In the book</span>
              {bookSentence}
            </blockquote>
          )}

          {examples && examples.length > 0 && (
            <div className={styles.examples}>
              <span className={styles.examplesLabel}>Examples</span>
              <ul>
                {examples.map((ex, i) => (
                  <li key={i}>{ex}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <footer 
          className={styles.footer}
          onClick={() => {
            closeModal()
            useUiStore.getState().toggleWordDeck()
          }}
          style={{ cursor: 'pointer' }}
          title="Open Word Deck drawer"
        >
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="2 8 6 12 14 4" />
          </svg>
          <span className={styles.footerNote}>Added to Word Deck (Click to open deck)</span>
        </footer>
      </div>
    </>
  )
}
