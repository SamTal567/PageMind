import { useCallback, useRef } from 'react'
import { useUiStore } from '../../store'
import { deleteAnnotationByHash } from '../../api/annotations'
import styles from './AnnotatedParagraph.module.css'

/**
 * Wraps a paragraph with:
 * - Hover / click note icon to open annotation modal
 * - Styled inline callout card with reactions, note, edit & delete controls
 */
export default function AnnotatedParagraph({
  children,
  paraHash,
  paraIndex,
  bookId,
  chapterId,
  annotation,
  onAnnotationSaved,
  passageText,
}) {
  const openModal = useUiStore((s) => s.openModal)
  const addToast = useUiStore((s) => s.addToast)
  const longPressTimer = useRef(null)

  // Extract raw string representation of children for context preview
  const getRawText = () => {
    if (typeof passageText === 'string') return passageText
    if (typeof children === 'string') return children
    if (Array.isArray(children)) {
      return children.map((c) => (typeof c === 'string' ? c : c?.props?.children || '')).join('')
    }
    return children?.props?.children || ''
  }

  const handleOpenAnnotation = useCallback((e) => {
    if (e) e.preventDefault()
    openModal('annotate', {
      paraHash,
      passageText: getRawText(),
      noteText: annotation?.note_text,
      emojis: annotation?.emojis,
    })
  }, [openModal, paraHash, annotation, children, passageText])

  const handleDeleteAnnotation = useCallback(async (e) => {
    if (e) e.stopPropagation()
    if (!bookId || !paraHash) return
    try {
      await deleteAnnotationByHash(bookId, paraHash)
      addToast('Annotation deleted', 'info')
      onAnnotationSaved?.()
    } catch (err) {
      addToast(`Failed to delete: ${err.message}`, 'error')
    }
  }, [bookId, paraHash, addToast, onAnnotationSaved])

  const onTouchStart = useCallback(() => {
    longPressTimer.current = setTimeout(() => {
      handleOpenAnnotation()
    }, 500)
  }, [handleOpenAnnotation])

  const onTouchEnd = useCallback(() => {
    clearTimeout(longPressTimer.current)
  }, [])

  const hasNote = Boolean(annotation?.note_text)
  const emojis = annotation?.emojis || []

  return (
    <div
      className={styles.paraWrap}
      data-reading-anchor
      data-para-hash={paraHash}
      data-para-index={paraIndex}
      onContextMenu={handleOpenAnnotation}
      onTouchStart={onTouchStart}
      onTouchEnd={onTouchEnd}
      onTouchCancel={onTouchEnd}
    >
      <div className={styles.paraContent}>
        {children}
        {/* Note icon button */}
        <button
          className={`${styles.noteIcon} ${hasNote || emojis.length > 0 ? styles.noteIconActive : ''}`}
          onClick={handleOpenAnnotation}
          aria-label={hasNote ? 'Edit note' : 'Add annotation'}
          title={hasNote ? 'Edit annotation' : 'Add note / reaction'}
        >
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M14 10l-4 4H3a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v7z" />
            <line x1="5" y1="6" x2="11" y2="6" />
            <line x1="5" y1="9" x2="8" y2="9" />
          </svg>
        </button>
      </div>

      {/* Inline Annotation Callout */}
      {(emojis.length > 0 || hasNote) && (
        <div className={styles.annotationCallout}>
          <div className={styles.calloutAccent} />
          
          <div className={styles.calloutMain}>
            <div className={styles.calloutHeader}>
              {emojis.length > 0 && (
                <div className={styles.emojiBadges}>
                  {emojis.map((emoji, i) => (
                    <span key={i} className={styles.emojiBadge} role="img" aria-label={`Reaction: ${emoji}`}>{emoji}</span>
                  ))}
                </div>
              )}
              
              <div className={styles.calloutActions}>
                <button
                  type="button"
                  className={styles.inlineActionBtn}
                  onClick={handleOpenAnnotation}
                  title="Edit Note"
                >
                  ✏️ Edit
                </button>
                <button
                  type="button"
                  className={styles.inlineActionBtn}
                  onClick={handleDeleteAnnotation}
                  title="Delete Note"
                >
                  🗑️
                </button>
              </div>
            </div>

            {hasNote && (
              <div className={styles.noteBody}>
                {annotation.note_text}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
