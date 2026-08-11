import React from 'react'
import { useReaderStore } from '../../store'
import styles from './ReaderFooter.module.css'

export default function ReaderFooter({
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

        {/* Font size controls */}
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

        {/* Slang & Quiz Action Triggers */}
        <button
          className={styles.rsvpBtn}
          style={{ background: 'rgba(236, 72, 153, 0.15)', borderColor: 'rgba(236, 72, 153, 0.3)', color: '#f472b6' }}
          onClick={onOpenSlang}
          title="Scan chapter slang & idioms"
          aria-label="Open slang deck"
        >
          🔥 Slang
        </button>

        <button
          className={styles.rsvpBtn}
          style={{ background: 'rgba(16, 185, 129, 0.15)', borderColor: 'rgba(16, 185, 129, 0.3)', color: '#34d399' }}
          onClick={onOpenQuiz}
          title="Take chapter quiz"
          aria-label="Open chapter quiz"
        >
          📝 Quiz
        </button>

        {/* RSVP */}
        {chapterText && (
          <button
            className={styles.rsvpBtn}
            onClick={handleRsvp}
            title="Speed read this chapter"
            aria-label="Open RSVP speed reader"
          >
            ⚡ RSVP
          </button>
        )}
      </div>
    </div>
  )
}
