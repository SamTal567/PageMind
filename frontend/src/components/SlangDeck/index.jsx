import { useState, useEffect } from 'react'
import { scanSlang } from '../../api/slang'
import styles from './SlangDeck.module.css'

export default function SlangDeck({ bookId, chapterId, onClose }) {
  const [phrases, setPhrases] = useState([])
  const [currentIndex, setCurrentIndex] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!bookId || !chapterId) return
    setIsLoading(true)
    setError(null)
    scanSlang({ bookId, chapterId })
      .then((data) => {
        if (data?.phrases?.length > 0) {
          setPhrases(data.phrases)
        } else {
          setPhrases([])
        }
      })
      .catch((err) => {
        setError(err.message || 'Failed to scan chapter slang')
      })
      .finally(() => setIsLoading(false))
  }, [bookId, chapterId])

  // Keyboard navigation
  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowRight' || e.key === 'Space') handleNext()
      if (e.key === 'ArrowLeft') handlePrev()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [currentIndex, phrases.length])

  function handleNext() {
    if (currentIndex < phrases.length - 1) {
      setCurrentIndex((i) => i + 1)
    }
  }

  function handlePrev() {
    if (currentIndex > 0) {
      setCurrentIndex((i) => i - 1)
    }
  }

  const current = phrases[currentIndex]

  return (
    <>
      <div className={styles.backdrop} onClick={onClose} />
      <div className={styles.modal} role="dialog" aria-label="Slang and Idioms Deck">
        {/* Top Instagram-Story Segmented Progress Bars */}
        <div className={styles.progressContainer}>
          {phrases.map((_, idx) => (
            <div key={idx} className={styles.progressBar}>
              <div
                className={styles.progressFill}
                style={{ width: idx <= currentIndex ? '100%' : '0%' }}
              />
            </div>
          ))}
        </div>

        {/* Header */}
        <header className={styles.header}>
          <div className={styles.titleGroup}>
            <span className={styles.icon}>🔥</span>
            <div>
              <h3 className={styles.title}>Slang & Idioms</h3>
              <span className={styles.counter}>
                {phrases.length > 0 ? `Phrase ${currentIndex + 1} of ${phrases.length}` : 'Scanning chapter...'}
              </span>
            </div>
          </div>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close modal">✕</button>
        </header>

        {/* Body */}
        {isLoading ? (
          <div className={styles.loading}>
            <div className={styles.spinner} />
            <p>Scanning chapter for idioms, figures of speech, & slang...</p>
          </div>
        ) : error ? (
          <div className={styles.empty}>
            <p>⚠️ {error}</p>
          </div>
        ) : phrases.length === 0 ? (
          <div className={styles.empty}>
            <p>✨ No obscure slang or idioms found in this chapter passage!</p>
          </div>
        ) : (
          <>
            <div className={styles.cardBody}>
              <div>
                <span className={styles.phraseBadge}>Literary & Cultural Expression</span>
                <h2 className={styles.phraseText}>"{current.phrase}"</h2>

                <div className={styles.comparisonBox}>
                  <div className={`${styles.meaningCard} ${styles.literal}`}>
                    <span className={styles.label}>🛑 Literal Meaning</span>
                    <p className={styles.meaningText}>{current.literal_meaning}</p>
                  </div>

                  <div className={`${styles.meaningCard} ${styles.actual}`}>
                    <span className={styles.label}>💡 Actual Meaning / Context</span>
                    <p className={styles.meaningText}>{current.actual_meaning}</p>
                  </div>
                </div>
              </div>

              {current.examples && current.examples.length > 0 && (
                <div className={styles.examplesWrap}>
                  <p className={styles.examplesHeader}>💬 Example Usages:</p>
                  <ul className={styles.exampleList}>
                    {current.examples.map((ex, i) => (
                      <li key={i} className={styles.exampleItem}>{ex}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Bottom Controls */}
            <footer className={styles.navControls}>
              <button
                className={styles.navBtn}
                onClick={handlePrev}
                disabled={currentIndex === 0}
              >
                ← Prev
              </button>

              <button
                className={styles.navBtn}
                onClick={handleNext}
                disabled={currentIndex === phrases.length - 1}
              >
                Next →
              </button>
            </footer>
          </>
        )}
      </div>
    </>
  )
}
