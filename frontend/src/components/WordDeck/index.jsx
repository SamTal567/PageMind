import { useState, useEffect } from 'react'
import { fsrs, Rating } from 'ts-fsrs'
import { useUiStore, useReaderStore } from '../../store'
import { getWordDeck, generateQuiz, updateWordFsrs, deleteWordCard } from '../../api/wordDeck'
import styles from './WordDeck.module.css'

const f = fsrs()

export default function WordDeck({ bookId }) {
  const [cards, setCards] = useState([])
  const [loading, setLoading] = useState(false)
  const [flipped, setFlipped] = useState(null)
  const [filter, setFilter] = useState('all') // 'all' | 'due'
  const wordDeckRefreshToken = useUiStore((s) => s.wordDeckRefreshToken)
  const addToast = useUiStore((s) => s.addToast)

  // Quiz state
  const [quiz, setQuiz] = useState(null)
  const [quizIdx, setQuizIdx] = useState(0)
  const [quizAnswer, setQuizAnswer] = useState(null)
  const [quizLoading, setQuizLoading] = useState(false)
  const currentChapter = useReaderStore((s) => s.currentChapter)

  // Fetch words on mount and when refresh token changes
  useEffect(() => {
    if (!bookId) return
    setLoading(true)
    getWordDeck(bookId)
      .then((data) => setCards(data || []))
      .catch(() => setCards([]))
      .finally(() => setLoading(false))
  }, [bookId, wordDeckRefreshToken])

  async function handleDeleteCard(e, cardId) {
    e.stopPropagation()
    setCards((prev) => prev.filter((c) => c.id !== cardId))
    try {
      await deleteWordCard(cardId)
      addToast('Word removed from deck', 'info')
    } catch {
      addToast('Failed to delete word', 'error')
    }
  }

  async function handleFsrsReview(e, card, ratingValue) {
    e.stopPropagation() // Don't flip card back immediately
    
    // Construct current card state for ts-fsrs
    const cardObj = {
      due: card.due ? new Date(card.due) : new Date(),
      stability: card.stability || 0,
      difficulty: card.difficulty || 0,
      elapsed_days: card.elapsed_days || 0,
      scheduled_days: card.scheduled_days || 0,
      reps: card.reps || 0,
      lapses: card.lapses || 0,
      state: card.state || 0,
      last_review: card.due ? new Date(card.due) : undefined
    }

    const schedulingCards = f.repeat(cardObj, new Date())
    const nextItem = schedulingCards[ratingValue]
    
    const fsrsPayload = {
      due: nextItem.card.due.toISOString(),
      stability: nextItem.card.stability,
      difficulty: nextItem.card.difficulty,
      elapsed_days: nextItem.card.elapsed_days,
      scheduled_days: nextItem.card.scheduled_days,
      reps: nextItem.card.reps,
      lapses: nextItem.card.lapses,
      state: nextItem.card.state
    }

    // Optimistic UI update
    setCards((prev) =>
      prev.map((c) => (c.id === card.id ? { ...c, ...fsrsPayload } : c))
    )
    setFlipped(null)

    try {
      await updateWordFsrs(card.id, fsrsPayload)
    } catch {
      // Revert if request fails
    }
  }

  async function handleQuiz() {
    if (!bookId) return
    setQuizLoading(true)
    try {
      const result = await generateQuiz(bookId, currentChapter)
      setQuiz(result.questions || [])
      setQuizIdx(0)
      setQuizAnswer(null)
    } catch {
      setQuiz(null)
    } finally {
      setQuizLoading(false)
    }
  }

  function handleQuizAnswer(option) {
    setQuizAnswer(option)
  }

  function nextQuestion() {
    setQuizAnswer(null)
    setQuizIdx((i) => i + 1)
  }

  function getDueStatus(card) {
    if (!card.due) return 'New'
    const due = new Date(card.due)
    const now = new Date()
    const diffHours = (due - now) / (1000 * 60 * 60)
    if (diffHours <= 0) return 'Due Now'
    if (diffHours < 24) return 'Due Today'
    const days = Math.round(diffHours / 24)
    return `In ${days}d`
  }

  const dueCount = cards.filter((c) => {
    const s = getDueStatus(c)
    return s === 'Due Now' || s === 'Due Today'
  }).length

  const displayCards = filter === 'due'
    ? cards.filter((c) => {
        const s = getDueStatus(c)
        return s === 'Due Now' || s === 'Due Today'
      })
    : cards

  // Quiz view
  if (quiz && quiz.length > 0) {
    const q = quiz[quizIdx]
    if (!q) {
      return (
        <div className={styles.deck}>
          <div className={styles.quizDone}>
            <h3 className={styles.quizDoneTitle}>Quiz Complete</h3>
            <p className={styles.quizDoneText}>Great job reviewing your vocabulary!</p>
            <button className={styles.quizBtn} onClick={() => setQuiz(null)}>
              Back to Word Deck
            </button>
          </div>
        </div>
      )
    }

    const isCorrect = quizAnswer === q.answer
    return (
      <div className={styles.deck}>
        <div className={styles.quizHeader}>
          <span className={styles.quizCount}>
            Question {quizIdx + 1} of {quiz.length}
          </span>
          <button className={styles.quizCloseBtn} onClick={() => setQuiz(null)} aria-label="Exit quiz">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
              <line x1="4" y1="4" x2="12" y2="12" /><line x1="12" y1="4" x2="4" y2="12" />
            </svg>
          </button>
        </div>
        <p className={styles.quizQuestion}>{q.question}</p>
        <div className={styles.quizOptions}>
          {(q.options || []).map((opt, i) => {
            let cls = styles.quizOption
            if (quizAnswer !== null) {
              if (opt === q.answer) cls += ` ${styles.quizOptionCorrect}`
              else if (opt === quizAnswer && !isCorrect) cls += ` ${styles.quizOptionWrong}`
            }
            return (
              <button
                key={i}
                className={cls}
                onClick={() => handleQuizAnswer(opt)}
                disabled={quizAnswer !== null}
              >
                {opt}
              </button>
            )
          })}
        </div>
        {quizAnswer !== null && (
          <button className={styles.quizBtn} onClick={nextQuestion}>
            {quizIdx + 1 < quiz.length ? 'Next Question' : 'See Results'}
          </button>
        )}
      </div>
    )
  }

  if (loading) {
    return (
      <div className={styles.empty}>
        <p>Loading words…</p>
      </div>
    )
  }

  if (cards.length === 0) {
    return (
      <div className={styles.empty}>
        <p>No words in your deck yet.</p>
        <p className={styles.hint}>Green-highlight any word while reading to add it here.</p>
      </div>
    )
  }

  return (
    <section className={styles.deck} aria-label="Word deck">
      <div className={styles.deckHeader}>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <button
            onClick={() => setFilter('all')}
            style={{
              background: filter === 'all' ? 'var(--pm-color-accent)' : 'transparent',
              color: filter === 'all' ? '#fff' : 'var(--pm-color-text-secondary)',
              border: '1px solid var(--pm-color-border)',
              borderRadius: '999px',
              padding: '0.25rem 0.65rem',
              fontSize: '0.8rem',
              cursor: 'pointer',
            }}
          >
            All ({cards.length})
          </button>
          <button
            onClick={() => setFilter('due')}
            style={{
              background: filter === 'due' ? 'var(--pm-color-accent)' : 'transparent',
              color: filter === 'due' ? '#fff' : 'var(--pm-color-text-secondary)',
              border: '1px solid var(--pm-color-border)',
              borderRadius: '999px',
              padding: '0.25rem 0.65rem',
              fontSize: '0.8rem',
              cursor: 'pointer',
            }}
          >
            Due ({dueCount})
          </button>
        </div>
        <button
          className={styles.quizBtn}
          onClick={handleQuiz}
          disabled={quizLoading || cards.length < 2}
        >
          {quizLoading ? 'Generating…' : 'Quiz Me'}
        </button>
      </div>
      <div className={styles.grid}>
        {displayCards.map((card) => {
          const dueStatus = getDueStatus(card)
          const isDue = dueStatus === 'Due Now' || dueStatus === 'Due Today'
          const sentenceSnippet = card.book_sentence
            ? (card.book_sentence.length > 110 ? card.book_sentence.slice(0, 110) + '…' : card.book_sentence)
            : ''

          return (
            <div
              key={card.id}
              className={`${styles.card} ${flipped === card.id ? styles.flipped : ''}`}
              onClick={() => setFlipped(flipped === card.id ? null : card.id)}
              role="button"
              tabIndex={0}
              aria-expanded={flipped === card.id}
              aria-label={`Word: ${card.word}. Click to reveal definition.`}
              onKeyDown={(e) => e.key === 'Enter' && setFlipped(flipped === card.id ? null : card.id)}
            >
              <div className={styles.front}>
                <span className={styles.word}>{card.word}</span>
                {card.part_of_speech && (
                  <span className={styles.pos}>{card.part_of_speech}</span>
                )}
                <span className={`${styles.dueBadge} ${isDue ? styles.dueBadgeActive : ''}`}>
                  {dueStatus}
                </span>
                <button
                  onClick={(e) => handleDeleteCard(e, card.id)}
                  title="Remove word from deck"
                  style={{
                    position: 'absolute',
                    top: '0.5rem',
                    right: '0.5rem',
                    background: 'transparent',
                    border: 'none',
                    color: 'var(--pm-color-text-tertiary)',
                    cursor: 'pointer',
                    padding: '0.2rem',
                  }}
                >
                  ✕
                </button>
                <span className={styles.flipHint}>Click to flip ↺</span>
              </div>

              <div className={styles.back}>
                <div className={styles.cardBackContent}>
                  <div className={styles.cardBackHeader}>
                    <span className={styles.cardBackWord}>{card.word}</span>
                    {card.part_of_speech && <span className={styles.cardBackPos}>{card.part_of_speech}</span>}
                  </div>

                  <div className={styles.cardBackBody}>
                    <p className={styles.definition}>{card.definition}</p>
                    {sentenceSnippet && (
                      <blockquote className={styles.sentence}>
                        "{sentenceSnippet}"
                      </blockquote>
                    )}
                  </div>

                  {/* FSRS Rating Buttons */}
                  <div className={styles.fsrsBar}>
                    <button
                      className={`${styles.fsrsBtn} ${styles.fsrsBtnAgain}`}
                      onClick={(e) => handleFsrsReview(e, card, Rating.Again)}
                      title="Forgot / Need to review soon"
                    >
                      Again
                    </button>
                    <button
                      className={`${styles.fsrsBtn} ${styles.fsrsBtnHard}`}
                      onClick={(e) => handleFsrsReview(e, card, Rating.Hard)}
                      title="Hard to recall"
                    >
                      Hard
                    </button>
                    <button
                      className={`${styles.fsrsBtn} ${styles.fsrsBtnGood}`}
                      onClick={(e) => handleFsrsReview(e, card, Rating.Good)}
                      title="Recalled with standard effort"
                    >
                      Good
                    </button>
                    <button
                      className={`${styles.fsrsBtn} ${styles.fsrsBtnEasy}`}
                      onClick={(e) => handleFsrsReview(e, card, Rating.Easy)}
                      title="Instantly remembered"
                    >
                      Easy
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}
