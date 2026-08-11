import { useState, useEffect } from 'react'
import { createAnnotation } from '../../api/annotations'
import { useUiStore } from '../../store'
import styles from './Annotations.module.css'

const EMOJI_SET = ['💭', '🔥', '❤️', '⭐', '🤔', '😤', '💡', '😂', '🌟']

export default function Annotations({ bookId, paraHash, chapterId, existingNote, existingEmojis, onClose, onSaved }) {
  const [note, setNote] = useState(existingNote || '')
  const [selectedEmojis, setSelectedEmojis] = useState(existingEmojis || [])
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const addToast = useUiStore((s) => s.addToast)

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

  async function handleSave() {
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
      setTimeout(() => onClose?.(), 400)
    } catch (err) {
      console.error('Save annotation error:', err)
      addToast(err.message || 'Failed to save annotation', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className={styles.drawer} role="dialog" aria-label="Add annotation">
      <header className={styles.header}>
        <h3 className={styles.title}>Annotate</h3>
        {onClose && (
          <button onClick={onClose} aria-label="Close">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
              <line x1="4" y1="4" x2="12" y2="12" /><line x1="12" y1="4" x2="4" y2="12" />
            </svg>
          </button>
        )}
      </header>

      <div className={styles.emojis} role="group" aria-label="Emoji reactions">
        {EMOJI_SET.map((emoji) => (
          <button
            key={emoji}
            className={`${styles.emojiBtn} ${selectedEmojis.includes(emoji) ? styles.selected : ''}`}
            onClick={() => toggleEmoji(emoji)}
            aria-pressed={selectedEmojis.includes(emoji)}
            aria-label={`React with ${emoji}`}
          >
            {emoji}
          </button>
        ))}
      </div>

      <label className={styles.noteLabel} htmlFor="annotation-note">
        Note
      </label>
      <textarea
        id="annotation-note"
        className={styles.textarea}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        maxLength={500}
        rows={4}
        placeholder="What are you thinking?"
      />
      <p className={styles.charCount}>{note.length}/500</p>

      <div className={styles.footer}>
        <button
          className={styles.saveBtn}
          onClick={handleSave}
          disabled={saving || saved || (note.trim() === '' && selectedEmojis.length === 0 && !existingNote && (!existingEmojis || existingEmojis.length === 0))}
        >
          {saved ? 'Saved ✓' : saving ? 'Saving…' : 'Save Annotation'}
        </button>
      </div>
    </div>
  )
}
