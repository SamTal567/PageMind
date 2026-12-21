import { useState } from 'react'

import { getPdfMediaFrameStyle } from '../../utils/readerContent'
import styles from './PdfMediaBlock.module.css'

export default function PdfMediaBlock({ block, onOpenPage }) {
  const [failed, setFailed] = useState(false)
  const label = block.caption || (!onOpenPage ? 'Book illustration' : `${block.type === 'table' ? 'Table' : 'Figure'} from PDF page ${block.source_page}`)

  return (
    <figure className={`${styles.figure} ${styles[block.type]}`} aria-label={label}>
      <div className={styles.frame} style={getPdfMediaFrameStyle(block)}>
        {failed
          ? <div className={styles.error} role="status">This image could not be loaded.</div>
          : <img src={block.url} alt={label} loading="lazy" onError={() => setFailed(true)} />}
      </div>
      <figcaption>
        {block.caption}
        {block.source_page && onOpenPage && (
          <button className={styles.source} onClick={()=>onOpenPage(block.source_page)}>
            View {block.type === 'table' ? 'table' : 'figure'} on PDF page {block.source_page} ↗
          </button>
        )}
      </figcaption>
    </figure>
  )
}
