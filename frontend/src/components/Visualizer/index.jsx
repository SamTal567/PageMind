import { useState } from 'react'
import { generateVisualization } from '../../api/visualizer'
import { resolveImageUrl } from '../../utils/imageUrl'
import styles from './Visualizer.module.css'

const MODES = [
  { id: 'scene', label: 'Scene', icon: '🏞' },
  { id: 'character', label: 'Character', icon: '🧑' },
  { id: 'mood', label: 'Mood', icon: '🌊' },
  { id: 'abstract', label: 'Abstract', icon: '✦' },
]

export default function Visualizer({ bookId, selectedText, paraHash, onClose }) {
  const [mode, setMode] = useState('scene')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  async function handleGenerate() {
    if (!selectedText) return
    setIsLoading(true)
    setError(null)
    try {
      const data = await generateVisualization({ bookId, selectedText, mode, paraHash })
      setResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className={styles.container} role="dialog" aria-label="Scene visualizer">
      <header className={styles.header}>
        <h2 className={styles.title}>Visualize</h2>
        {onClose && (
          <button onClick={onClose} aria-label="Close visualizer">✕</button>
        )}
      </header>

      <div className={styles.modes} role="group" aria-label="Visualization mode">
        {MODES.map((m) => (
          <button
            key={m.id}
            className={`${styles.modeBtn} ${mode === m.id ? styles.active : ''}`}
            onClick={() => setMode(m.id)}
            aria-pressed={mode === m.id}
          >
            <span aria-hidden="true">{m.icon}</span>
            {m.label}
          </button>
        ))}
      </div>

      {selectedText && (
        <blockquote className={styles.passage}>{selectedText}</blockquote>
      )}

      <button
        className={styles.generateBtn}
        onClick={handleGenerate}
        disabled={isLoading || !selectedText}
      >
        {isLoading ? 'Generating Scene…' : 'Generate Image'}
      </button>

      {error && (
        <p className={styles.error} role="alert">{error}</p>
      )}

      {result?.image_url && (
        <figure className={styles.imageWrapper}>
          <img
            src={resolveImageUrl(result.image_url)}
            alt={`AI visualization: ${mode} mode for selected passage`}
            className={styles.image}
          />
        </figure>
      )}
    </div>
  )
}
