import React from 'react'
import { useReaderStore } from '../../store'
import styles from './ReaderFooter.module.css'

export default function ReaderFooter({
  pdf,
  toolbarHidden,
  currentChapter,
  totalChapters,
  minutesLeft,
  handleRsvp,
  onOpenSlang,
  onOpenQuiz,
  chapterText,
}) {
  const { fontSize, setFontSize } = useReaderStore()

  return (
    <div className={`${styles.barWrap} ${toolbarHidden ? styles.barHidden : ''}`}>
      <div className={styles.pill}>

        {/* Chapter position */}
        <span className={styles.chapInfo}>
          {totalChapters > 0 ? `Ch. ${currentChapter} / ${totalChapters}` : ''}
        </span>

        <div className={styles.divider} />

        {!pdf && <>
        <button
          className={styles.iconBtn}
          onClick={() => setFontSize(fontSize - 1)}
          disabled={fontSize <= 14}
          title="Decrease font size"
          aria-label="Decrease font size"
        >
          A<sup>−</sup>
        </button>

        <span className={styles.fontSizeLabel}>{fontSize}px</span>

        <button
          className={styles.iconBtn}
          onClick={() => setFontSize(fontSize + 1)}
          disabled={fontSize >= 24}
          title="Increase font size"
          aria-label="Increase font size"
        >
          A<sup>+</sup>
        </button>

        <div className={styles.divider} />

        {/* Reading time */}
        {minutesLeft > 0 && (
          <span className={styles.timeLeft}>~{minutesLeft} min</span>
        )}

        </>}
        <button
          className={styles.studyBtn}
          onClick={onOpenSlang}
          title="Scan chapter slang & idioms"
          aria-label="Open slang deck"
        >
          Phrases
        </button>

        <button
          className={styles.studyBtn}
          onClick={onOpenQuiz}
          title="Take chapter quiz"
          aria-label="Open chapter quiz"
        >
          Quiz
        </button>

        {/* RSVP */}
        {chapterText && (
          <button
            className={styles.rsvpBtn}
            onClick={handleRsvp}
            title="Speed read this chapter"
            aria-label="Open RSVP speed reader"
          >
            RSVP
          </button>
        )}
      </div>
    </div>
  )
}
