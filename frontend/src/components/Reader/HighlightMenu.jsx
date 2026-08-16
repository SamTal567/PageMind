import { useEffect, useCallback, useState } from 'react'
import { useUiStore, useReaderStore, useRsvpStore } from '../../store'
import { saveHighlight } from '../../api/highlights'
import { defineWord } from '../../api/wordDeck'
import { generateVisualization } from '../../api/visualizer'
import styles from './HighlightMenu.module.css'

const ACTIONS = [
  { id: 'yellow',   label: 'Save Quote', color: 'var(--pm-color-highlight-yellow)', accent: '#D4A100' },
  { id: 'green',    label: 'Define',     color: 'var(--pm-color-highlight-green)',  accent: '#2E8B57' },
  { id: 'pink',     label: 'Visualise',  color: 'var(--pm-color-highlight-pink)',   accent: '#C2507A' },
  { id: 'rsvp',     label: 'Speed Read', color: 'var(--pm-color-bg-tertiary)',      accent: '#6366F1' },
  { id: 'annotate', label: 'Annotate',   color: 'var(--pm-color-text-primary)',     accent: '#8B4513' },
]

export default function HighlightMenu({ bookId, onHighlightSaved }) {
  const activeModal = useUiStore((s) => s.activeModal)
  const modalPayload = useUiStore((s) => s.modalPayload)
  const closeModal = useUiStore((s) => s.closeModal)
  const addToast = useUiStore((s) => s.addToast)
  const incrementWordDeckRefresh = useUiStore((s) => s.incrementWordDeckRefresh)
  const openModal = useUiStore((s) => s.openModal)
  const currentChapter = useReaderStore((s) => s.currentChapter)
  const { loadWords, openOverlay: openRsvp } = useRsvpStore()
  const [loading, setLoading] = useState(null)

  // Close on Escape
  const onKeyDown = useCallback((e) => {
    if (e.key === 'Escape') closeModal()
  }, [closeModal])

  useEffect(() => {
    if (activeModal === 'highlight-menu') {
      document.addEventListener('keydown', onKeyDown)
      return () => document.removeEventListener('keydown', onKeyDown)
    }
  }, [activeModal, onKeyDown])

  if (activeModal !== 'highlight-menu') return null

  const selectedText = modalPayload?.text || ''

  // Deterministic fallback hash if DOM node wasn't directly inside a data-para-hash element
  const getStableHash = (text) => {
    let hash = 0
    for (let i = 0; i < text.length; i++) {
      hash = (hash << 5) - hash + text.charCodeAt(i)
      hash |= 0
    }
    return Math.abs(hash).toString(16).slice(0, 8)
  }

  const paraHash = modalPayload?.paraHash || (selectedText ? getStableHash(selectedText) : 'fallback')

  // Clamp popup position to stay comfortably within the browser viewport
  const rawX = modalPayload?.x ?? 300
  const rawY = modalPayload?.y ?? 200
  const clampedX = Math.max(120, Math.min(rawX, window.innerWidth - 120))
  const clampedY = rawY < 75 ? rawY + 35 : rawY // Flip below selection if too close to top

  async function handleAction(colorId) {
    setLoading(colorId)

    try {
      if (colorId === 'yellow') {
        await saveHighlight({
          bookId: Number(bookId),
          chapterId: currentChapter,
          paraHash,
          color: 'yellow',
          text: selectedText,
        })
        addToast('Quote saved', 'success')
        onHighlightSaved?.()
      } else if (colorId === 'green') {
        const word = selectedText.split(/\s+/)[0]
        const wordToDefine = selectedText.split(/\s+/).length <= 3 ? selectedText : word
        const result = await defineWord({
          bookId: Number(bookId),
          chapterId: currentChapter,
          word: wordToDefine,
          sentence: selectedText,
        })
        incrementWordDeckRefresh()
        openModal('dictionary', {
          word: result.word || wordToDefine,
          definition: result.definition,
          partOfSpeech: result.part_of_speech,
          examples: result.examples || [],
          bookSentence: selectedText,
          x: modalPayload?.x,
          y: modalPayload?.y,
        })
        return // don't close — open dictionary modal
      } else if (colorId === 'rsvp') {
        loadWords(selectedText)
        openRsvp()
        closeModal()
        return
      } else if (colorId === 'pink') {
        const result = await generateVisualization({
          bookId: Number(bookId),
          selectedText,
          mode: 'scene',
          paraHash,
        })
        openModal('visualizer-result', { imageUrl: result.image_url, prompt: result.prompt, text: selectedText })
        return // don't close modal — open a new one
      } else if (colorId === 'annotate') {
        openModal('annotate', { text: selectedText, paraHash })
        return
      }
    } catch (err) {
      addToast(`Failed: ${err.message}`, 'error')
    } finally {
      setLoading(null)
    }

    closeModal()
  }

  return (
    <>
      {/* Click-away backdrop */}
      <div className={styles.backdrop} onClick={closeModal} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Highlight options"
        className={styles.menu}
        style={{
          top: `${clampedY}px`,
          left: `${clampedX}px`,
        }}
      >
        <div className={styles.arrow} />
        {ACTIONS.map((action) => (
          <button
            key={action.id}
            className={styles.actionBtn}
            onClick={() => handleAction(action.id)}
            disabled={loading !== null}
            aria-label={action.label}
          >
            <span
              className={styles.actionDot}
              style={{ background: action.accent }}
            />
            <span className={styles.actionLabel}>
              {loading === action.id ? '…' : action.label}
            </span>
          </button>
        ))}
      </div>
    </>
  )
}
