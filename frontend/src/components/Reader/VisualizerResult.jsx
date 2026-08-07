import { useEffect, useCallback, useState } from 'react'
import { useUiStore } from '../../store'
import { resolveImageUrl } from '../../utils/imageUrl'
import styles from './VisualizerResult.module.css'

/**
 * Modal that shows a generated visualization image from the "Visualise" highlight action.
 */
export default function VisualizerResult() {
  const activeModal = useUiStore((s) => s.activeModal)
  const modalPayload = useUiStore((s) => s.modalPayload)
  const closeModal = useUiStore((s) => s.closeModal)
  const [loaded, setLoaded] = useState(false)

  const onKeyDown = useCallback(
    (e) => { if (e.key === 'Escape') closeModal() },
    [closeModal]
  )

  useEffect(() => {
    if (activeModal === 'visualizer-result') {
      setLoaded(false)
      document.addEventListener('keydown', onKeyDown)
      return () => document.removeEventListener('keydown', onKeyDown)
    }
  }, [activeModal, onKeyDown])

  if (activeModal !== 'visualizer-result') return null

  const { imageUrl, prompt, text } = modalPayload || {}
  const src = resolveImageUrl(imageUrl)

  return (
    <>
      <div className={styles.backdrop} onClick={closeModal} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Visualization result"
        className={styles.modal}
      >
        <header className={styles.header}>
          <h2 className={styles.title}>Scene Visualization</h2>
          <button
            className={styles.closeBtn}
            onClick={closeModal}
            aria-label="Close visualization"
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
              <line x1="4" y1="4" x2="12" y2="12" />
              <line x1="12" y1="4" x2="4" y2="12" />
            </svg>
          </button>
        </header>

        <div className={styles.imageWrap}>
          {!loaded && (
            <div className={styles.loading}>
              <div className={styles.spinner} />
              <span>Loading image...</span>
            </div>
          )}
          {imageUrl && (
            <img
              src={src}
              alt={prompt || 'Generated visualization'}
              className={`${styles.image} ${loaded ? styles.imageLoaded : ''}`}
              onLoad={() => setLoaded(true)}
            />
          )}
        </div>

        {text && (
          <blockquote className={styles.passage}>
            {text.length > 200 ? text.slice(0, 200) + '...' : text}
          </blockquote>
        )}

        {prompt && (
          <p className={styles.prompt}>
            <span className={styles.promptLabel}>AI Prompt:</span> {prompt}
          </p>
        )}
      </div>
    </>
  )
}
