import { useState, useRef, useCallback, useEffect } from 'react'
import Annotations from '../Annotations'
import styles from './AnnotatedParagraph.module.css'

/**
 * Wraps a paragraph with:
 * - Right-click / long-press to open annotation drawer
 * - Note icon if annotation has a note
 * - Emoji badges if annotation has emojis
 */
export default function AnnotatedParagraph({
  children,
  paraHash,
  bookId,
  chapterId,
  annotation,
  onAnnotationSaved,
}) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const longPressTimer = useRef(null)
  const triggerRef = useRef(null)
  const drawerRef = useRef(null)

  const handleContextMenu = useCallback((e) => {
    e.preventDefault()
    triggerRef.current = document.activeElement
    setDrawerOpen(true)
  }, [])

  const onTouchStart = useCallback(() => {
    longPressTimer.current = setTimeout(() => {
      triggerRef.current = document.activeElement
      setDrawerOpen(true)
    }, 500)
  }, [])

  const onTouchEnd = useCallback(() => {
    clearTimeout(longPressTimer.current)
  }, [])

  const closeDrawer = useCallback(() => {
    setDrawerOpen(false)
    // Restore focus to trigger element
    if (triggerRef.current && triggerRef.current.focus) {
      triggerRef.current.focus()
    }
  }, [])

  // Focus trap + Escape to close
  useEffect(() => {
    if (!drawerOpen) return
    const el = drawerRef.current
    if (el) {
      const firstFocusable = el.querySelector('button, textarea, [tabindex]')
      firstFocusable?.focus()
    }
    const onKey = (e) => {
      if (e.key === 'Escape') closeDrawer()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [drawerOpen, closeDrawer])

  const hasNote = annotation?.note_text
  const emojis = annotation?.emojis || []

  return (
    <div
      className={styles.paraWrap}
      data-para-hash={paraHash}
      onContextMenu={handleContextMenu}
      onTouchStart={onTouchStart}
      onTouchEnd={onTouchEnd}
      onTouchCancel={onTouchEnd}
    >
      <div className={styles.paraContent}>
        {children}
        {/* Always show annotate button (visible on hover/focus), filled if has note */}
        <button
          className={`${styles.noteIcon} ${hasNote ? styles.noteIconActive : ''}`}
          onClick={() => {
            triggerRef.current = document.activeElement
            setDrawerOpen(true)
          }}
          aria-label={hasNote ? 'View note' : 'Add annotation'}
        >
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M14 10l-4 4H3a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v7z" />
            <line x1="5" y1="6" x2="11" y2="6" />
            <line x1="5" y1="9" x2="8" y2="9" />
          </svg>
        </button>
      </div>

      {(emojis.length > 0 || hasNote) && (
        <div className={styles.annotationFooter}>
          {emojis.length > 0 && (
            <div className={styles.emojiBadges} role="group" aria-label="Emoji reactions">
              {emojis.map((emoji, i) => (
                <span key={i} className={styles.emojiBadge} role="img" aria-label={`Reaction: ${emoji}`}>{emoji}</span>
              ))}
            </div>
          )}
          {hasNote && (
            <div className={styles.inlineNoteCard} role="complementary" aria-label="Annotation note">
              {annotation.note_text}
            </div>
          )}
        </div>
      )}

      {drawerOpen && (
        <>
          <div
            className={styles.drawerBackdrop}
            onClick={closeDrawer}
            aria-hidden="true"
          />
          <div className={styles.drawerPosition} ref={drawerRef}>
            <Annotations
              bookId={bookId}
              paraHash={paraHash}
              chapterId={chapterId}
              existingNote={annotation?.note_text}
              existingEmojis={annotation?.emojis}
              onClose={closeDrawer}
              onSaved={onAnnotationSaved}
            />
          </div>
        </>
      )}
    </div>
  )
}
