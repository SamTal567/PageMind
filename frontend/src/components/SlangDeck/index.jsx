import { useState, useEffect } from 'react'
import { scanSlang } from '../../api/slang'
import { defineWord } from '../../api/wordDeck'
import { useUiStore } from '../../store'
import styles from './SlangDeck.module.css'

export default function SlangDeck({ bookId, chapterId, onClose }) {
  const [phrases, setPhrases] = useState([])
  const [currentIndex, setCurrentIndex] = useState(0)
  const [activeTab, setActiveTab] = useState('breakdown') // 'breakdown' | 'challenge'
  const [challengeAnswers, setChallengeAnswers] = useState({}) // { [phraseIdx]: selectedOptionIndex }
  const [addedWords, setAddedWords] = useState({}) // { [phrase]: 'idle' | 'loading' | 'added' }
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  const addToast = useUiStore((s) => s.addToast)
  const incrementWordDeckRefresh = useUiStore((s) => s.incrementWordDeckRefresh)

  useEffect(() => {
    if (!bookId || !chapterId) return
    setIsLoading(true)
    setError(null)
    scanSlang(bookId, chapterId)
      .then((data) => {
        if (data?.phrases?.length > 0) {
          setPhrases(data.phrases)
        } else {
          setPhrases([])
        }
      })
      .catch((err) => {
        const detail = err.response?.data?.detail
        let errorMsg = 'Failed to scan chapter slang'
        if (Array.isArray(detail)) {
          errorMsg = detail.map((d) => d.msg || `${d.loc?.join('.')}: ${d.type}`).join(', ')
        } else if (typeof detail === 'string') {
          errorMsg = detail
        } else if (err.message) {
          errorMsg = err.message
        }
        setError(errorMsg)
      })
      .finally(() => setIsLoading(false))
  }, [bookId, chapterId])

  // Reset tab on card change
  useEffect(() => {
    setActiveTab('breakdown')
  }, [currentIndex])

  // Keyboard navigation
  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowRight' || e.key === 'Space') {
        if (e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
          e.preventDefault()
          setCurrentIndex((i) => Math.min(i + 1, phrases.length - 1))
        }
      }
      if (e.key === 'ArrowLeft') {
        if (e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
          e.preventDefault()
          setCurrentIndex((i) => Math.max(i - 1, 0))
        }
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose, phrases.length])

  // Touch swipe support for mobile
  const [touchStart, setTouchStart] = useState(null)
  const [touchEnd, setTouchEnd] = useState(null)

  function handleTouchStart(e) {
    setTouchEnd(null)
    setTouchStart(e.targetTouches[0].clientX)
  }

  function handleTouchMove(e) {
    setTouchEnd(e.targetTouches[0].clientX)
  }

  function handleTouchEnd() {
    if (!touchStart || !touchEnd) return
    const distance = touchStart - touchEnd
    if (distance > 50) handleNext()
    if (distance < -50) handlePrev()
  }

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

  // 1-Click Add to Word Deck
  async function handleAddToWordDeck(phraseObj) {
    const wordKey = phraseObj.phrase
    if (addedWords[wordKey] === 'added') {
      addToast(`"${wordKey}" is already in your Word Deck!`, 'info')
      return
    }

    setAddedWords((prev) => ({ ...prev, [wordKey]: 'loading' }))
    try {
      await defineWord({
        bookId: Number(bookId),
        chapterId: Number(chapterId || 1),
        word: phraseObj.phrase,
        sentence: phraseObj.examples?.[0] || phraseObj.actual_meaning,
      })
      setAddedWords((prev) => ({ ...prev, [wordKey]: 'added' }))
      incrementWordDeckRefresh()
      addToast(`"${phraseObj.phrase}" added to Word Deck! 🗂️`, 'success')
    } catch (err) {
      setAddedWords((prev) => ({ ...prev, [wordKey]: 'idle' }))
      addToast(`Could not add to Word Deck: ${err.message}`, 'error')
    }
  }

  const current = phrases[currentIndex]

  // Challenge selection handler
  const handleSelectChallenge = (optionIdx) => {
    setChallengeAnswers((prev) => ({ ...prev, [currentIndex]: optionIdx }))
  }

  return (
    <>
      <div className={styles.backdrop} onClick={onClose} />
      <div
        className={styles.modal}
        role="dialog"
        aria-label="Slang, Idioms and Cultural Expressions Deck"
        onTouchStart={handleTouchStart}
        onTouchMove={handleTouchMove}
        onTouchEnd={handleTouchEnd}
      >
        {/* Top Instagram-Story Segmented Progress Bars */}
        <div className={styles.progressContainer}>
          {phrases.map((_, idx) => (
            <div
              key={idx}
              className={styles.progressBar}
              onClick={() => setCurrentIndex(idx)}
              title={`Jump to phrase ${idx + 1}`}
            >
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
              <h3 className={styles.title}>Idioms & Slang Coach</h3>
              <span className={styles.counter}>
                {phrases.length > 0 ? `Expression ${currentIndex + 1} of ${phrases.length}` : 'Scanning chapter...'}
              </span>
            </div>
          </div>

          <div className={styles.headerActions}>
            {current && (
              <button
                className={`${styles.deckAddBtn} ${addedWords[current.phrase] === 'added' ? styles.deckAdded : ''}`}
                onClick={() => handleAddToWordDeck(current)}
                disabled={addedWords[current.phrase] === 'loading'}
                title="Save this idiom to your FSRS Word Deck"
              >
                {addedWords[current.phrase] === 'added'
                  ? '✓ In Word Deck'
                  : addedWords[current.phrase] === 'loading'
                  ? 'Saving…'
                  : '➕ Add to Word Deck'}
              </button>
            )}
            <button className={styles.closeBtn} onClick={onClose} aria-label="Close modal">
              ✕
            </button>
          </div>
        </header>

        {/* Body */}
        {isLoading ? (
          <div className={styles.loading}>
            <div className={styles.spinner} />
            <p>Scanning chapter for obscure idioms, rhetorical figures & cultural expressions...</p>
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
            {/* Tab Navigation */}
            <div className={styles.tabBar}>
              <button
                className={`${styles.tabBtn} ${activeTab === 'breakdown' ? styles.tabBtnActive : ''}`}
                onClick={() => setActiveTab('breakdown')}
              >
                📖 Expression Breakdown
              </button>
              {current?.challenge && (
                <button
                  className={`${styles.tabBtn} ${activeTab === 'challenge' ? styles.tabBtnActive : ''}`}
                  onClick={() => setActiveTab('challenge')}
                >
                  🎯 Test Yourself
                  {challengeAnswers[currentIndex] === undefined && (
                    <span className={styles.challengeDot} />
                  )}
                </button>
              )}
            </div>

            <div className={styles.cardBody} aria-live="polite" aria-atomic="true">
              {activeTab === 'breakdown' ? (
                <>
                  {/* Top Phrase Banner */}
                  <div className={styles.phraseTopRow}>
                    <span className={styles.toneBadge}>
                      {current.tone_tag || '💬 Casual Everyday'}
                    </span>
                    <h2 className={styles.phraseText}>"{current.phrase}"</h2>
                  </div>

                  {/* Side-by-Side Comparison Box */}
                  <div className={styles.comparisonBox}>
                    <div className={`${styles.meaningCard} ${styles.literal}`}>
                      <span className={styles.label}>🛑 Literal Meaning</span>
                      <p className={styles.meaningText}>{current.literal_meaning}</p>
                    </div>

                    <div className={`${styles.meaningCard} ${styles.actual}`}>
                      <span className={styles.label}>💡 Actual Nuance & Subtext</span>
                      <p className={styles.meaningText}>{current.actual_meaning}</p>
                    </div>
                  </div>

                  {/* Modern Equivalent & Communication Use Case */}
                  {(current.modern_equivalent || current.best_use_case) && (
                    <div className={styles.modernCard}>
                      {current.modern_equivalent && (
                        <div className={styles.modernRow}>
                          <span className={styles.modernLabel}>⚡ Modern Everyday Translation:</span>
                          <span className={styles.modernValue}>"{current.modern_equivalent}"</span>
                        </div>
                      )}
                      {current.best_use_case && (
                        <div className={styles.useCaseRow}>
                          <span className={styles.useCaseLabel}>💼 When to Use:</span>
                          <span className={styles.useCaseValue}>{current.best_use_case}</span>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Origin / Etymology Story ("Did You Know?") */}
                  {current.origin_story && (
                    <div className={styles.originCard}>
                      <div className={styles.originHeader}>
                        <span>📜 Etymology & Origin Story</span>
                      </div>
                      <p className={styles.originText}>{current.origin_story}</p>
                    </div>
                  )}

                  {/* Example Usages */}
                  {current.examples && current.examples.length > 0 && (
                    <div className={styles.examplesWrap}>
                      <p className={styles.examplesHeader}>💬 Realistic Conversation Examples:</p>
                      <ul className={styles.exampleList}>
                        {current.examples.map((ex, i) => (
                          <li key={i} className={styles.exampleItem}>{ex}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              ) : (
                /* Micro-Challenge / Test Yourself View */
                <div className={styles.challengeContainer}>
                  <div className={styles.challengeBadge}>🎯 Practical Micro-Challenge</div>
                  <h3 className={styles.challengeTitle}>"{current.phrase}" in Context</h3>
                  <p className={styles.challengeScenario}>{current.challenge?.scenario}</p>

                  <div className={styles.challengeOptions}>
                    {current.challenge?.options?.map((opt, optIdx) => {
                      const selected = challengeAnswers[currentIndex] === optIdx
                      const hasAnswered = challengeAnswers[currentIndex] !== undefined
                      const isCorrect = optIdx === current.challenge.correct_index
                      
                      let optionClass = styles.challengeOption
                      if (hasAnswered) {
                        if (isCorrect) optionClass += ` ${styles.optionCorrect}`
                        else if (selected) optionClass += ` ${styles.optionIncorrect}`
                      } else if (selected) {
                        optionClass += ` ${styles.optionSelected}`
                      }

                      return (
                        <button
                          key={optIdx}
                          className={optionClass}
                          onClick={() => handleSelectChallenge(optIdx)}
                          disabled={hasAnswered}
                        >
                          <span className={styles.optLetter}>
                            {String.fromCharCode(65 + optIdx)}
                          </span>
                          <span className={styles.optText}>{opt}</span>
                          {hasAnswered && isCorrect && <span className={styles.optIcon}>✓</span>}
                          {hasAnswered && selected && !isCorrect && <span className={styles.optIcon}>✕</span>}
                        </button>
                      )
                    })}
                  </div>

                  {challengeAnswers[currentIndex] !== undefined && (
                    <div
                      className={`${styles.feedbackCard} ${
                        challengeAnswers[currentIndex] === current.challenge.correct_index
                          ? styles.feedbackCorrect
                          : styles.feedbackIncorrect
                      }`}
                    >
                      <span className={styles.feedbackTitle}>
                        {challengeAnswers[currentIndex] === current.challenge.correct_index
                          ? '🎉 Spot On!'
                          : '💡 Not Quite!'}
                      </span>
                      <p className={styles.feedbackText}>{current.challenge.explanation}</p>
                    </div>
                  )}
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

              <div className={styles.navIndicator}>
                {currentIndex + 1} / {phrases.length}
              </div>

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
