import { useState, useEffect } from 'react'
import { generateQuiz, submitQuiz } from '../../api/quiz'
import styles from './Quiz.module.css'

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
        question: currentQ.question,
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
      // Final submission — compute score from userAnswers to avoid React state lag (off-by-one)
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

  function handleRetry() {
    setCurrentIndex(0)
    setSelectedOption(null)
    setIsAnswerSubmitted(false)
    setUserAnswers([])
    setScore(0)
    setIsQuizComplete(false)
  }

  return (
    <>
      <div className={styles.backdrop} onClick={onClose} />
      <div className={styles.modal} role="dialog" aria-label="Chapter Quiz">
        {/* Header */}
        <header className={styles.header}>
          <div className={styles.titleGroup}>
            <span className={styles.icon}>📝</span>
            <div>
              <h3 className={styles.title}>Chapter Quiz</h3>
              <p className={styles.subtitle}>Test your vocabulary & reading comprehension</p>
            </div>
          </div>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close quiz">✕</button>
        </header>

        {/* Progress bar */}
        {!isLoading && questions.length > 0 && !isQuizComplete && (
          <div className={styles.progressContainer}>
            <div className={styles.track}>
              <div
                className={styles.fill}
                style={{ width: `${((currentIndex + 1) / questions.length) * 100}%` }}
              />
            </div>
          </div>
        )}

        {/* Body */}
        {isLoading ? (
          <div className={styles.loading}>
            <div className={styles.spinner} />
            <p>Generating custom quiz from chapter text & vocabulary...</p>
          </div>
        ) : error ? (
          <div className={styles.empty}>
            <p>⚠️ {error}</p>
          </div>
        ) : questions.length === 0 ? (
          <div className={styles.empty}>
            <p>✨ No quiz questions could be generated for this chapter text.</p>
          </div>
        ) : isQuizComplete ? (
          /* Score Screen */
          <div className={styles.scoreSummary}>
            <div className={styles.badgeCircle}>
              {Math.round((score / questions.length) * 100)}%
            </div>
            <h2 className={styles.scoreTitle}>
              {score / questions.length >= 0.8
                ? '🎉 Excellent Reading!'
                : score / questions.length >= 0.5
                ? '👍 Good Effort!'
                : '📖 Keep Reading & Practicing!'}
            </h2>
            <p className={styles.scoreSubtitle}>
              You scored {score} out of {questions.length} questions correctly
              {chapterTitle ? ` on “${chapterTitle}”` : ` on Chapter ${chapterId}`}.
            </p>
            <div style={{ display: 'flex', gap: '12px' }}>
              <button className={styles.actionBtn} onClick={handleRetry}>
                🔄 Retry Quiz
              </button>
              <button
                className={styles.actionBtn}
                style={{ background: 'rgba(255,255,255,0.1)', color: '#fff' }}
                onClick={onClose}
              >
                Close
              </button>
            </div>
          </div>
        ) : (
          /* Question Screen */
          <>
            <div className={styles.body}>
              <div className={styles.questionMeta}>
                <span className={styles.questionBadge}>{currentQ.type || 'Comprehension'}</span>
                <span className={styles.counter}>Question {currentIndex + 1} of {questions.length}</span>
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
                  <p className={styles.expHeader}>
                    {selectedOption === currentQ.answer ? '💡 Correct Explanation' : 'ℹ️ Key Insight'}
                  </p>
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
