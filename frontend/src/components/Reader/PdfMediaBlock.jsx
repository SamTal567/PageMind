import { useState } from 'react'

import { getPdfMediaFrameStyle } from '../../utils/readerContent'
import styles from './PdfMediaBlock.module.css'

export default function PdfMediaBlock({ block }) {
  const [failed, setFailed] = useState(false)
  const label = block.caption || `${block.type === 'table' ? 'Table' : 'Figure'} from PDF page ${block.source_page}`

  return (
    <figure className={`${styles.figure} ${styles[block.type]}`} aria-label={label}>
      <div className={styles.frame} style={getPdfMediaFrameStyle(block)}>
        {failed
          ? <div className={styles.error} role="status">This PDF visual could not be loaded.</div>
          : <img src={block.url} alt={label} loading="lazy" onError={() => setFailed(true)} />}
      </div>
      {block.caption && <figcaption>{block.caption}</figcaption>}
    </figure>
  )
}
