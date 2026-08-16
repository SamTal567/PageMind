import { useState } from 'react'
import { useUiStore } from '../../store'
import { resolveImageUrl } from '../../utils/imageUrl'
import styles from './InlineVisual.module.css'

/**
 * Inline visualization image that appears between paragraphs.
 * Shows a loading shimmer, then fades in. Clicking opens the full-screen Lightbox.
 */
export default function InlineVisual({ imageUrl, prompt, isAuto = false, onLoad: onImageLoad }) {
  const [loaded, setLoaded] = useState(false)
  const [errored, setErrored] = useState(false)
  const openModal = useUiStore((s) => s.openModal)

  if (errored || !imageUrl) return null

  const src = resolveImageUrl(imageUrl)

  function handleImageClick() {
    openModal('visualizer-result', { imageUrl, prompt })
  }

  return (
    <figure className={styles.figure} onClick={handleImageClick} title="Click to expand fullscreen">
      {!loaded && (
        <div className={styles.shimmer} aria-hidden="true">
          <div className={styles.shimmerBar} />
          <span className={styles.loadingText}>Loading Scene Visual...</span>
        </div>
      )}
      <img
        src={src}
        alt={prompt || 'Scene visualization'}
        className={`${styles.image} ${loaded ? styles.imageLoaded : ''}`}
        onLoad={() => {
          setLoaded(true)
          if (onImageLoad) onImageLoad()
        }}
        onError={() => setErrored(true)}
        loading="lazy"
      />
      {loaded && (
        <figcaption className={styles.caption}>
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="8" cy="8" r="6.5" />
            <path d="M5.5 6.5C5.5 5.12 6.62 4 8 4s2.5 1.12 2.5 2.5c0 1.03-.74 1.88-1.72 2.07-.19.04-.28.07-.28.43" />
            <circle cx="8" cy="11.5" r="0.5" fill="currentColor" />
          </svg>
          <span>{isAuto ? '🎨 Key Scene (Auto Visual)' : '✦ FLUX Visual Scene'}</span>
          <span className={styles.expandHint}>🔍 Click to expand</span>
        </figcaption>
      )}
    </figure>
  )
}
