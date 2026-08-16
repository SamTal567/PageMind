import { useState, useEffect } from 'react'
import { generateQuiz, submitQuiz } from '../../api/quiz'
import { defineWord } from '../../api/wordDeck'
import { useUiStore } from '../../store'
import styles from './Quiz.module.css'

const CATEGORY_MAP = {
  'Word Nuance': { icon: '🎯', label: 'Word Nuance', color: '#38bdf8', bg: 'rgba(56, 189, 248, 0.15)', border: 'rgba(56, 189, 248, 0.3)' },
  'Real-World Communication': { icon: '💬', label: 'Communication', color: '#a78bfa', bg: 'rgba(167, 139, 250, 0.15)', border: 'rgba(167, 139, 250, 0.3)' },
  'Diction Upgrade': { icon: '✨', label: 'Diction Upgrade', color: '#fbbf24', bg: 'rgba(251, 191, 36, 0.15)', border: 'rgba(251, 191, 36, 0.3)' },
  'Natural Collocation': { icon: '🧩', label: 'Collocation', color: '#34d399', bg: 'rgba(52, 211, 153, 0.15)', border: 'rgba(52, 211, 153, 0.3)' },
  'Subtext & Rhetoric': { icon: '🔍', label: 'Subtext & Rhetoric', color: '#f472b6', bg: 'rgba(244, 114, 182, 0.15)', border: 'rgba(244, 114, 182, 0.3)' },
}

export default function Quiz({ bookId, chapterId, chapterTitle, onClose }) {
  const [questions, setQuestions] = useState([])
  const [currentIndex, setCurrentIndex] = useState(0)
  const [selectedOption, setSelectedOption] = useState(null)
  const [isAnswerSubmitted, setIsAnswerSubmitted] = useState(false)
  const [userAnswers, setUserAnswers] = useState([])
  const [score, setScore] = useState(0)
  const [isQuizComplete, setIsQuizComplete] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  // 1-Click Word Deck addition state
  const [addedWords, setAddedWords] = useState(new Set())
  const [addingWord, setAddingWord] = useState(null)

  const addToast = useUiStore((s) => s.addToast)
  const incrementWordDeckRefresh = useUiStore((s) => s.incrementWordDeckRefresh)

  useEffect(() => {
    if (!bookId || !chapterId) return
    setIsLoading(true)
    setError(null)
    generateQuiz({ bookId, chapterId })
      .then((data) => {
        if (data?.questions?.length > 0) {
          setQuestions(data.questions)
        } else {
          setQuestions([])
        }
      })
      .catch((err) => {
        setError(err.message || 'Failed to generate chapter quiz')
      })
      .finally(() => setIsLoading(false))
  }, [bookId, chapterId])

  const currentQ = questions[currentIndex]

  function handleSelectOption(opt) {
    if (isAnswerSubmitted) return
    setSelectedOption(opt)
  }

  function checkAnswerMatch(selectedOpt, answer, optIdx, options) {
    if (!selectedOpt || !answer) return false
    const s = String(selectedOpt).trim().toLowerCase()
    const a = String(answer).trim().toLowerCase()
    
    // Direct exact match
    if (s === a) return true

    // Letter index match (e.g. answer = "A" or "A:" and index is 0)
    const letter = String.fromCharCode(65 + optIdx).toLowerCase()
    if (a === letter || a === `${letter}:` || a.startsWith(`${letter})`) || a.startsWith(`${letter}.`)) {
      if (selectedOpt === options[optIdx]) return true
    }

    // Prefix stripped match (e.g. "A: Darker stories" vs "Darker stories")
    const cleanSelected = s.replace(/^[a-d][:\.\)]\s*/, '')
    const cleanAnswer = a.replace(/^[a-d][:\.\)]\s*/, '')
    if (cleanSelected === cleanAnswer) return true
    if (cleanSelected.length > 2 && cleanAnswer.includes(cleanSelected)) return true
    if (cleanAnswer.length > 2 && cleanSelected.includes(cleanAnswer)) return true

    return false
  }

  function handleConfirmAnswer() {
    if (!selectedOption || isAnswerSubmitted) return
    setIsAnswerSubmitted(true)
    const optIdx = (currentQ.options || []).indexOf(selectedOption)
    const isCorrect = checkAnswerMatch(selectedOption, currentQ.answer, optIdx, currentQ.options || [])
    if (isCorrect) {
      setScore((s) => s + 1)
    }
    setUserAnswers((prev) => [
      ...prev,
      {
        questionIndex: currentIndex,
        question: currentQ.question,
        category: currentQ.category || 'Word Nuance',
        targetWord: currentQ.target_word,
        selected: selectedOption,
        answer: currentQ.answer,
        correct: isCorrect,
      },
    ])
  }

  async function handleNextQuestion() {
    if (currentIndex < questions.length - 1) {
      setCurrentIndex((i) => i + 1)
      setSelectedOption(null)
      setIsAnswerSubmitted(false)
    } else {
      // Final submission — compute score from userAnswers to avoid React state lag
      setIsQuizComplete(true)
      const finalScore = userAnswers.filter((a) => a.correct).length
      try {
        await submitQuiz({
          bookId,
          chapterId,
          score: finalScore,
          total: questions.length,
          answers: userAnswers,
        })
      } catch (err) {
        console.warn('Failed to save quiz score:', err)
      }
    }
  }

  async function handleAddWordToDeck(targetWord) {
    if (!targetWord || addedWords.has(targetWord.toLowerCase())) return
    setAddingWord(targetWord)
    try {
      await defineWord({
        bookId: Number(bookId),
        chapterId: Number(chapterId),
        word: targetWord,
        sentence: currentQ?.question || `Word encountered in Chapter ${chapterId} quiz`,
      })
      setAddedWords((prev) => new Set([...prev, targetWord.toLowerCase()]))
      incrementWordDeckRefresh()
      addToast(`Added "${targetWord}" to Word Deck! 🗂️`, 'success')
    } catch (err) {
      addToast(`Failed to add word: ${err.message}`, 'error')
    } finally {
      setAddingWord(null)
    }
  }

  function handleRetry() {
    setCurrentIndex(0)
    setSelectedOption(null)
    setIsAnswerSubmitted(false)
    setUserAnswers([])
    setScore(0)
    setIsQuizComplete(false)
  }

  // Get active category badge styling
  const catConfig = CATEGORY_MAP[currentQ?.category] || {
    icon: '🎯',
    label: currentQ?.category || 'Vocabulary',
    color: '#60a5fa',
    bg: 'rgba(59, 130, 246, 0.15)',
    border: 'rgba(59, 130, 246, 0.3)'
  }

  // Extract distinct target words across all questions for summary review
  const allTargetWords = Array.from(new Set(
    questions.map((q) => q.target_word).filter(Boolean)
  ))

  return (
    <>
      <div className={styles.backdrop} onClick={onClose} />
      <div className={styles.modal} role="dialog" aria-label="Vocabulary & Communication Quiz">
        {/* Header */}
        <header className={styles.header}>
          <div className={styles.titleGroup}>
            <span className={styles.icon}>🎯</span>
            <div>
              <h3 className={styles.title}>Vocabulary & Communication Coach</h3>
              <p className={styles.subtitle}>Master literary nuance, diction, & practical expression</p>
            </div>
          </div>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close quiz">✕</button>
        </header>

        {/* Question Map / Navigator Pills */}
        {!isLoading && questions.length > 0 && !isQuizComplete && (
          <div className={styles.navigatorContainer}>
            <div className={styles.navigatorPills}>
              {questions.map((_, idx) => {
                const answerRecord = userAnswers.find((a) => a.questionIndex === idx)
                let pillClass = styles.navPill
                if (idx === currentIndex) pillClass += ` ${styles.navPillActive}`
                if (answerRecord) {
                  pillClass += answerRecord.correct ? ` ${styles.navPillCorrect}` : ` ${styles.navPillWrong}`
                }
                return (
                  <div
                    key={idx}
                    className={pillClass}
                    title={`Question ${idx + 1}`}
                  >
                    {answerRecord ? (answerRecord.correct ? '✓' : '✕') : idx + 1}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Body */}
        {isLoading ? (
          <div className={styles.loading}>
            <div className={styles.spinner} />
            <p>Generating 10–12 Vocabulary & Communication questions from this chapter...</p>
            <span style={{ fontSize: '12px', color: '#64748b' }}>Analyzing word nuance, diction upgrades, and subtext</span>
          </div>
        ) : error ? (
          <div className={styles.empty}>
            <p>⚠️ {error}</p>
          </div>
        ) : questions.length === 0 ? (
          <div className={styles.empty}>
            <p>✨ No vocabulary questions could be generated for this chapter text.</p>
          </div>
        ) : isQuizComplete ? (
          /* Score Screen & Communication Insights */
          <div className={styles.scoreSummary}>
            <div className={styles.badgeCircle}>
              {Math.round((score / questions.length) * 100)}%
            </div>
            <h2 className={styles.scoreTitle}>
              {score / questions.length >= 0.8
                ? '🌟 Master Communicator!'
                : score / questions.length >= 0.5
                ? '👏 Strong Vocabulary Recall!'
                : '📖 Great Practice Session!'}
            </h2>
            <p className={styles.scoreSubtitle}>
              You scored <b>{score} out of {questions.length}</b> questions correctly
              {chapterTitle ? ` on “${chapterTitle}”` : ` on Chapter ${chapterId}`}.
            </p>

            {/* Target Words Learned from this Quiz */}
            {allTargetWords.length > 0 && (
              <div className={styles.summaryVocabBox}>
                <p className={styles.summaryVocabHeader}>🗂️ Words Featured in this Quiz:</p>
                <div className={styles.summaryWordPills}>
                  {allTargetWords.map((word) => {
                    const isAdded = addedWords.has(word.toLowerCase())
                    return (
                      <button
                        key={word}
                        className={`${styles.summaryWordPill} ${isAdded ? styles.summaryWordAdded : ''}`}
                        onClick={() => handleAddWordToDeck(word)}
                        disabled={isAdded || addingWord === word}
                      >
                        {isAdded ? `✓ ${word}` : `+ ${word}`}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            <div style={{ display: 'flex', gap: '12px', marginTop: '8px' }}>
              <button className={styles.actionBtn} onClick={handleRetry}>
                🔄 Retry Quiz
              </button>
              <button
                className={styles.actionBtn}
                style={{ background: 'rgba(255,255,255,0.1)', color: '#fff', boxShadow: 'none' }}
                onClick={onClose}
              >
                Done
              </button>
            </div>
          </div>
        ) : (
          /* Question Screen */
          <>
            <div className={styles.body}>
              <div className={styles.questionMeta}>
                <span
                  className={styles.questionBadge}
                  style={{
                    background: catConfig.bg,
                    borderColor: catConfig.border,
                    color: catConfig.color,
                  }}
                >
                  {catConfig.icon} {catConfig.label}
                </span>
                <span className={styles.counter}>
                  Question {currentIndex + 1} of {questions.length}
                </span>
              </div>

              <h3 className={styles.questionText}>{currentQ.question}</h3>

              <div className={styles.optionsList}>
                {(currentQ.options || []).map((opt, idx) => {
                  const isSelected = selectedOption === opt
                  const isCorrectAnswer = checkAnswerMatch(opt, currentQ.answer, idx, currentQ.options || [])
                  let cardState = ''
                  if (isAnswerSubmitted) {
                    if (isCorrectAnswer) cardState = styles.correct
                    else if (isSelected && !isCorrectAnswer) cardState = styles.wrong
                  } else if (isSelected) {
                    cardState = styles.selected
                  }

                  return (
                    <button
                      key={idx}
                      className={`${styles.optionCard} ${cardState}`}
                      onClick={() => handleSelectOption(opt)}
                      disabled={isAnswerSubmitted}
                    >
                      <span className={styles.bullet}>
                        {isAnswerSubmitted && isCorrectAnswer ? '✓' : isAnswerSubmitted && isSelected ? '✕' : String.fromCharCode(65 + idx)}
                      </span>
                      <span>{opt}</span>
                    </button>
                  )
                })}
              </div>

              {isAnswerSubmitted && (
                <div className={styles.explanationBox}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
                    <p className={styles.expHeader}>
                      {checkAnswerMatch(selectedOption, currentQ.answer, (currentQ.options || []).indexOf(selectedOption), currentQ.options || [])
                        ? '💡 Key Nuance & Insight'
                        : 'ℹ️ Linguistic Distinction'}
                    </p>
                    {currentQ.target_word && (
                      <button
                        className={`${styles.addDeckBtn} ${addedWords.has(currentQ.target_word.toLowerCase()) ? styles.addDeckBtnSuccess : ''}`}
                        onClick={() => handleAddWordToDeck(currentQ.target_word)}
                        disabled={addedWords.has(currentQ.target_word.toLowerCase()) || addingWord === currentQ.target_word}
                      >
                        {addedWords.has(currentQ.target_word.toLowerCase())
                          ? `✓ In Word Deck`
                          : addingWord === currentQ.target_word
                          ? `Adding...`
                          : `➕ Add "${currentQ.target_word}" to Deck`}
                      </button>
                    )}
                  </div>
                  <p className={styles.expText}>
                    {currentQ.explanation || `The correct answer is: "${currentQ.answer}".`}
                  </p>
                </div>
              )}
            </div>

            <footer className={styles.footer}>
              {!isAnswerSubmitted ? (
                <button
                  className={styles.actionBtn}
                  onClick={handleConfirmAnswer}
                  disabled={!selectedOption}
                >
                  Check Answer
                </button>
              ) : (
                <button className={styles.actionBtn} onClick={handleNextQuestion}>
                  {currentIndex < questions.length - 1 ? 'Next Question →' : 'See Final Score 🏆'}
                </button>
              )}
            </footer>
          </>
        )}
      </div>
    </>
  )
}

