import { useState, useEffect } from 'react'
import { getBookGallery, deleteGalleryEntity } from '../../api/gallery'
import { resolveImageUrl } from '../../utils/imageUrl'
import styles from './Gallery.module.css'

export default function Gallery({ bookId, onClose }) {
  const [entities, setEntities] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [selectedEntity, setSelectedEntity] = useState(null)
  const [error, setError] = useState(null)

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
    } catch (err) {
      alert(`Failed to delete card: ${err.message}`)
    }
  }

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
          ) : (
            <div className={styles.grid}>
              {entities.map((item) => (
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
