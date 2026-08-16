import { useState, useEffect, useCallback } from 'react'
import { createAnnotation, deleteAnnotationByHash } from '../../api/annotations'
import { useUiStore } from '../../store'
import styles from './Annotations.module.css'

const EMOJI_SET = ['💭', '🔥', '❤️', '⭐', '💡', '🤔', '😤', '😂', '🌟', '📌']

const QUICK_TAGS = ['#insight', '#favorite', '#character', '#theme', '#question', '#quote']

export default function Annotations({
  bookId,
  paraHash,
  chapterId,
  passageText,
  existingNote,
  existingEmojis,
  onClose,
  onSaved,
}) {
  const [note, setNote] = useState(existingNote || '')
  const [selectedEmojis, setSelectedEmojis] = useState(existingEmojis || [])
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [saved, setSaved] = useState(false)
  const addToast = useUiStore((s) => s.addToast)

  const hasExisting = Boolean(existingNote || (existingEmojis && existingEmojis.length > 0))

  useEffect(() => {
    setNote(existingNote || '')
    setSelectedEmojis(existingEmojis || [])
    setSaved(false)
  }, [paraHash, existingNote, existingEmojis])

  function toggleEmoji(emoji) {
    setSelectedEmojis((prev) =>
      prev.includes(emoji) ? prev.filter((e) => e !== emoji) : [...prev, emoji]
    )
  }

  function handleAddTag(tag) {
    setNote((prev) => {
      const clean = prev.trim()
      if (clean.includes(tag)) return prev
      return clean ? `${clean} ${tag} ` : `${tag} `
    })
  }

  const handleSave = useCallback(async () => {
    if (!bookId || !paraHash) {
      addToast('Missing book or paragraph information', 'error')
      return
    }
    setSaving(true)
    try {
      await createAnnotation({
        bookId: Number(bookId),
        paraHash,
        chapterId: Number(chapterId || 1),
        noteText: note.trim() || null,
        emojis: selectedEmojis,
      })
      setSaved(true)
      addToast('Annotation saved', 'success')
      onSaved?.()
      setTimeout(() => onClose?.(), 300)
    } catch (err) {
      console.error('Save annotation error:', err)
      addToast(err.message || 'Failed to save annotation', 'error')
    } finally {
      setSaving(false)
    }
  }, [bookId, paraHash, chapterId, note, selectedEmojis, addToast, onSaved, onClose])

  async function handleDelete() {
    if (!bookId || !paraHash) return
    setDeleting(true)
    try {
      await deleteAnnotationByHash(bookId, paraHash)
      addToast('Annotation removed', 'info')
      onSaved?.()
      onClose?.()
    } catch (err) {
      addToast(`Failed to remove: ${err.message}`, 'error')
    } finally {
      setDeleting(false)
    }
  }

  // Keyboard shortcut: Ctrl/Cmd + Enter to save
  useEffect(() => {
    function handleKeyDown(e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault()
        handleSave()
      } else if (e.key === 'Escape') {
        onClose?.()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [handleSave, onClose])

  return (
    <div className={styles.drawer} role="dialog" aria-label="Add annotation">
      {/* Header */}
      <header className={styles.header}>
        <div className={styles.headerTitleGroup}>
          <span className={styles.headerIcon}>✍️</span>
          <div>
            <h3 className={styles.title}>{hasExisting ? 'Edit Annotation' : 'Add Note & Reaction'}</h3>
            <span className={styles.subtitle}>Attach personal thoughts & reactions to this passage</span>
          </div>
        </div>
        {onClose && (
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close">
            ✕
          </button>
        )}
      </header>

      {/* Context Passage Preview (if available) */}
      {passageText && (
        <div className={styles.passagePreview}>
          <p className={styles.passageQuote}>
            "{passageText.length > 200 ? passageText.slice(0, 200) + '…' : passageText}"
          </p>
        </div>
      )}

      {/* Emoji Reaction Tray */}
      <div className={styles.section}>
        <span className={styles.sectionLabel}>Reactions</span>
        <div className={styles.emojis} role="group" aria-label="Emoji reactions">
          {EMOJI_SET.map((emoji) => {
            const isSelected = selectedEmojis.includes(emoji)
            return (
              <button
                key={emoji}
                className={`${styles.emojiBtn} ${isSelected ? styles.emojiSelected : ''}`}
                onClick={() => toggleEmoji(emoji)}
                aria-pressed={isSelected}
                aria-label={`React with ${emoji}`}
              >
                {emoji}
              </button>
            )
          })}
        </div>
      </div>

      {/* Note Textarea */}
      <div className={styles.section}>
        <div className={styles.noteHeaderRow}>
          <label className={styles.sectionLabel} htmlFor="annotation-note">
            Personal Note
          </label>
          <span className={styles.charCount}>{note.length}/500</span>
        </div>

        <textarea
          id="annotation-note"
          className={styles.textarea}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          maxLength={500}
          rows={4}
          placeholder="What caught your attention? Jot down a reflection, character insight, or question..."
          autoFocus
        />

        {/* Quick Tag Chips */}
        <div className={styles.tagChips}>
          <span className={styles.tagChipsLabel}>Quick tags:</span>
          {QUICK_TAGS.map((tag) => (
            <button
              key={tag}
              type="button"
              className={styles.tagChip}
              onClick={() => handleAddTag(tag)}
            >
              {tag}
            </button>
          ))}
        </div>
      </div>

      {/* Footer Controls */}
      <div className={styles.footer}>
        {hasExisting ? (
          <button
            type="button"
            className={styles.deleteBtn}
            onClick={handleDelete}
            disabled={deleting || saving}
          >
            {deleting ? 'Removing…' : '🗑️ Remove'}
          </button>
        ) : (
          <span className={styles.shortcutHint}>Tip: Press <b>Ctrl + Enter</b> to save</span>
        )}

        <div className={styles.rightActions}>
          <button
            type="button"
            className={styles.cancelBtn}
            onClick={onClose}
          >
            Cancel
          </button>
          <button
            type="button"
            className={styles.saveBtn}
            onClick={handleSave}
            disabled={saving || saved || (note.trim() === '' && selectedEmojis.length === 0 && !hasExisting)}
          >
            {saved ? 'Saved ✓' : saving ? 'Saving…' : 'Save Note'}
          </button>
        </div>
      </div>
    </div>
  )
}
