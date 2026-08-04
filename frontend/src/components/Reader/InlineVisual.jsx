import { useState } from 'react'
import styles from './InlineVisual.module.css'

/**
 * Inline visualization image that appears between paragraphs.
 * Shows a loading shimmer while the image loads, then fades in.
 */
export default function InlineVisual({ imageUrl, prompt }) {
  const [loaded, setLoaded] = useState(false)
  const [errored, setErrored] = useState(false)

  if (errored) return null

  const src = imageUrl.startsWith('http') ? imageUrl : `http://localhost:8000${imageUrl}`

  return (
    <figure className={styles.figure}>
      {!loaded && (
        <div className={styles.shimmer} aria-hidden="true">
          <div className={styles.shimmerBar} />
        </div>
      )}
      <img
        src={src}
        alt={prompt || 'Scene visualization'}
        className={`${styles.image} ${loaded ? styles.imageLoaded : ''}`}
        onLoad={() => setLoaded(true)}
        onError={() => setErrored(true)}
        loading="lazy"
      />
      {loaded && prompt && (
        <figcaption className={styles.caption}>
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="8" cy="8" r="6.5" />
            <path d="M5.5 6.5C5.5 5.12 6.62 4 8 4s2.5 1.12 2.5 2.5c0 1.03-.74 1.88-1.72 2.07-.19.04-.28.07-.28.43" />
            <circle cx="8" cy="11.5" r="0.5" fill="currentColor" />
          </svg>
          <span>AI-generated scene</span>
        </figcaption>
      )}
    </figure>
  )
}
