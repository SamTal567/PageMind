import { useState, useEffect } from 'react'
import { getBookGallery, deleteGalleryEntity } from '../../api/gallery'
import { useUiStore } from '../../store'
import { resolveImageUrl } from '../../utils/imageUrl'
import styles from './Gallery.module.css'

export default function Gallery({ bookId, onClose }) {
  const [entities, setEntities] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [selectedEntity, setSelectedEntity] = useState(null)
  const [categoryFilter, setCategoryFilter] = useState('all') // 'all' | 'character' | 'world' | 'location'
  const [error, setError] = useState(null)
  const addToast = useUiStore((s) => s.addToast)

  useEffect(() => {
    if (!bookId) return
    setIsLoading(true)
    setError(null)
    getBookGallery(bookId)
      .then((data) => {
        setEntities(data || [])
      })
      .catch((err) => {
        setError(err.message || 'Failed to load gallery')
      })
      .finally(() => setIsLoading(false))
  }, [bookId])

  async function handleDelete(entityId) {
    try {
      await deleteGalleryEntity(entityId)
      setEntities((prev) => prev.filter((e) => e.id !== entityId))
      setSelectedEntity(null)
      addToast('Character card removed', 'success')
    } catch (err) {
      addToast(`Failed to delete card: ${err.message}`, 'error')
    }
  }

  const filteredEntities = categoryFilter === 'all'
    ? entities
    : entities.filter((e) => (e.entity_type || 'character').toLowerCase() === categoryFilter.toLowerCase())

  return (
    <>
      <div className={styles.backdrop} onClick={onClose} />
      <div className={styles.modal} role="dialog" aria-label="Character & World Wiki Gallery">
        {/* Header */}
        <header className={styles.header}>
          <div className={styles.titleGroup}>
            <span className={styles.icon}>🌐</span>
            <div>
              <h2 className={styles.title}>Character & World Wiki</h2>
              <p className={styles.subtitle}>Interactive visual encyclopedia & lore deck for this book</p>
            </div>
          </div>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close wiki">✕</button>
        </header>

        {/* Filter Pills */}
        {!isLoading && entities.length > 0 && (
          <div style={{ display: 'flex', gap: '0.5rem', padding: '0.5rem 1.5rem', borderBottom: '1px solid var(--pm-color-border, rgba(255,255,255,0.08))' }}>
            {['all', 'character', 'location', 'world'].map((cat) => (
              <button
                key={cat}
                onClick={() => setCategoryFilter(cat)}
                style={{
                  background: categoryFilter === cat ? 'var(--pm-color-accent, #6366f1)' : 'transparent',
                  color: categoryFilter === cat ? '#fff' : 'var(--pm-color-text-secondary, #94a3b8)',
                  border: '1px solid var(--pm-color-border, rgba(255,255,255,0.1))',
                  borderRadius: '999px',
                  padding: '0.2rem 0.75rem',
                  fontSize: '0.8rem',
                  textTransform: 'capitalize',
                  cursor: 'pointer',
                }}
              >
                {cat === 'all' ? `All (${entities.length})` : `${cat}s`}
              </button>
            ))}
          </div>
        )}

        {/* Body */}
        <div className={styles.body}>
          {isLoading ? (
            <div className={styles.loading}>
              <div className={styles.spinner} />
              <p>Loading character profiles & world lore...</p>
            </div>
          ) : error ? (
            <div className={styles.empty}>
              <p>⚠️ {error}</p>
            </div>
          ) : entities.length === 0 ? (
            <div className={styles.empty}>
              <p>🎨 No character cards generated yet!</p>
              <p style={{ fontSize: '13px', color: '#64748b' }}>
                Highlight a passage in the reader, click <b>"Visualize"</b> ➔ <b>"Character"</b> to auto-generate a portrait and AI bio summary card here.
              </p>
            </div>
          ) : filteredEntities.length === 0 ? (
            <div className={styles.empty}>
              <p>No cards matching "{categoryFilter}".</p>
            </div>
          ) : (
            <div className={styles.grid}>
              {filteredEntities.map((item) => (
                <div
                  key={item.id}
                  className={styles.card}
                  onClick={() => setSelectedEntity(item)}
                >
                  <div className={styles.imgWrap}>
                    <img
                      src={resolveImageUrl(item.image_url)}
                      alt={item.entity_name}
                      className={styles.portrait}
                      onError={(e) => {
                        e.target.onerror = null
                        e.target.src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200"><rect fill="%231e293b" width="200" height="200"/><text fill="%2394a3b8" font-family="sans-serif" font-size="48" dy="16" font-weight="bold" x="50%" y="50%" text-anchor="middle">🎨</text></svg>'
                      }}
                    />
                    <span className={styles.badge}>{item.entity_type || 'Character'}</span>
                  </div>
                  <div className={styles.cardInfo}>
                    <h3 className={styles.name}>{item.entity_name}</h3>
                    <p className={styles.bioSnippet}>
                      {item.bio || 'AI generated character profile card.'}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Expanded Detail View Modal */}
      {selectedEntity && (
        <div className={styles.detailOverlay} onClick={() => setSelectedEntity(null)}>
          <div className={styles.detailCard} onClick={(e) => e.stopPropagation()}>
            <img
              src={resolveImageUrl(selectedEntity.image_url)}
              alt={selectedEntity.entity_name}
              className={styles.detailImg}
            />
            <div className={styles.detailContent}>
              <div>
                <span className={styles.badge} style={{ position: 'static' }}>
                  {selectedEntity.entity_type || 'Character'} Profile
                </span>
                <h2 className={styles.detailName}>{selectedEntity.entity_name}</h2>
                <p className={styles.detailBio}>
                  {selectedEntity.bio || 'Detailed background profile and character lore.'}
                </p>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <button
                  className={styles.deleteBtn}
                  onClick={() => handleDelete(selectedEntity.id)}
                >
                  🗑️ Remove Card
                </button>

                <button
                  className={styles.closeBtn}
                  onClick={() => setSelectedEntity(null)}
                >
                  ✕
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
