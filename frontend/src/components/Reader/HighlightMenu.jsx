import { useEffect, useCallback, useState } from 'react'
import { useUiStore, useReaderStore, useRsvpStore } from '../../store'
import { saveHighlight } from '../../api/highlights'
import { defineWord } from '../../api/wordDeck'
import Illustrate from './Illustrate'
import styles from './HighlightMenu.module.css'

import Study from './Study'
import { addPhrase, saveMessage } from '../../utils/phrases'

const ACTIONS = [
  { id: 'save-phrase', label: 'Save phrase', accent: 'var(--pm-color-accent)' },
  { id: 'lab', label: 'Practise', accent:'#286456' },
  { id: 'pink', label: 'Illustrate', accent:'#b55452' },
  { id: 'study', label: 'Coach & audio', accent: '#377863' },
  { id: 'yellow',   label: 'Save Quote', color: 'var(--pm-color-highlight-yellow)', accent: '#D4A100' },
  { id: 'green',    label: 'Define',     color: 'var(--pm-color-highlight-green)',  accent: '#2E8B57' },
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

  if (activeModal === 'illustrate') return <Illustrate bookId={bookId} text={modalPayload.text} close={closeModal} open={openModal}/>
  if (activeModal === 'study') return <Study text={modalPayload.text} close={closeModal} />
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

  const paraHash = modalPayload?.page ? 'pdf-'+modalPayload.page+'-'+getStableHash(selectedText) : modalPayload?.paraHash || (selectedText ? getStableHash(selectedText) : 'fallback')

  // Clamp popup position to stay comfortably within the browser viewport
  const rawY = modalPayload?.y ?? 200
  const clampedX = window.innerWidth / 2
  const clampedY = Math.min(window.innerHeight - 10, Math.max(175, rawY - 10))

  async function handleAction(colorId) {
    if (colorId === 'save-phrase') {
      const result = addPhrase(selectedText, {
        bookId, chapter: currentChapter, page: modalPayload.page, context: modalPayload.context,
      })
      addToast(saveMessage(result), result.error ? 'error' : result.changed ? 'success' : 'info')
      window.getSelection()?.removeAllRanges()
      return closeModal()
    }
    if (colorId === 'study') return openModal('study', { text: selectedText })
    if (colorId === 'lab') return openModal('lab',{text:selectedText})
    if (colorId === 'pink') return openModal('illustrate',{text:selectedText})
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
