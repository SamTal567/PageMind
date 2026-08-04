import styles from './Gallery.module.css'

export default function Gallery({ bookId }) {
  // Populated as user visualizes characters/places while reading
  const items = []

  return (
    <section className={styles.gallery} aria-label="Character and world gallery">
      <h2 className={styles.title}>Gallery</h2>
      <p className={styles.subtitle}>Characters & places visualized as you read</p>

      {items.length === 0 ? (
        <div className={styles.empty}>
          <p>No gallery items yet.</p>
          <p className={styles.hint}>
            Pink-highlight a character description or place to generate a visualization.
            Named characters and places appear here automatically.
          </p>
        </div>
      ) : (
        <div className={styles.grid}>
          {items.map((item) => (
            <article key={item.id} className={styles.card}>
              <div className={styles.imageWrap}>
                <img src={item.image_path} alt={item.entity_name} />
              </div>
              <div className={styles.info}>
                <h3 className={styles.entityName}>{item.entity_name}</h3>
                <span className={styles.entityType}>{item.entity_type}</span>
                {item.bio && <p className={styles.bio}>{item.bio}</p>}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
