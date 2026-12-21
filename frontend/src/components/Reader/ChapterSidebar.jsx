import { useEffect, useState } from 'react'
import { useReaderStore } from '../../store'
import { listChapters } from '../../api/chapters'
import { listBookmarks, deleteBookmark } from '../../api/bookmarks'
import { listHighlights } from '../../api/highlights'
import { listAnnotations } from '../../api/annotations'
import styles from './Reader.module.css'

export default function ChapterSidebar({ goPage, goChapter, bookId, bookTitle, coverUrl, totalChapters, isOpen, onClose }) {
  const [chapters, setChapters] = useState([])
  const [bookmarks, setBookmarks] = useState([])
  const [highlights, setHighlights] = useState([])
  const [annotations, setAnnotations] = useState([])
  const [loading, setLoading] = useState(false)
  const [activeTab, setActiveTab] = useState('chapters') // 'chapters', 'bookmarks', 'journal'
  const currentChapter = useReaderStore((s) => s.currentChapter)
  const [loadError, setLoadError] = useState(false)

  useEffect(() => {
    if (!isOpen || !bookId) return
    setLoading(true)
    setLoadError(false)
    Promise.all([
      listChapters(bookId),
      listBookmarks(bookId),
      listHighlights(bookId),
      listAnnotations(bookId),
    ])
      .then(([chs, bms, hls, anns]) => {
        setChapters(chs)
        setBookmarks(bms)
        setHighlights(hls)
        setAnnotations(anns)
      })
      .catch(() => setLoadError(true))
      .finally(() => setLoading(false))
  }, [isOpen, bookId])

  const bookmarkedChapters = new Set(bookmarks.map((b) => b.chapter_num))

  const chapterCount = totalChapters || chapters.length
  const spinePercent = chapterCount > 0 ? (currentChapter / chapterCount) * 100 : 0

  return (
    <>
      {/* Dimmed backdrop */}
      {isOpen && (
        <div
          className={styles.backdrop}
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <nav
        className={`${styles.chSidebar} ${isOpen ? styles.chSidebarOpen : ''}`}
        aria-label="Chapter list"
        aria-hidden={!isOpen}
        inert={isOpen ? undefined : ""}
        onKeyDown={e => { if (e.key === "Escape") onClose() }}
      >
        {loadError && <p role="alert">Could not load the list. Reopen to try again.</p>}
        {/* Header with book info */}
        <div className={styles.chHeader}>
          <div className={styles.chHeaderThumb}>
            {coverUrl ? (
              <img src={coverUrl} alt="" />
            ) : (
              <div style={{
                width: '100%', height: '100%',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontFamily: 'var(--pm-font-display)', fontSize: '1.25rem',
                color: 'var(--pm-color-text-muted)', fontWeight: 300,
              }}>
                {bookTitle?.[0] || '?'}
              </div>
            )}
          </div>
          <div className={styles.chHeaderInfo}>
            <h2 className={styles.chHeaderTitle}>{bookTitle || 'Book'}</h2>
            {chapterCount > 0 && (
              <p className={styles.chHeaderMeta}>{chapterCount} chapters</p>
            )}
          </div>
          <button
            className={styles.chCloseBtn}
            onClick={onClose}
            aria-label="Close chapter list"
          >
            ✕
          </button>
        </div>

        {loading && <p className={styles.chHint}>Loading chapters…</p>}

        {/* Tabs: Chapters / Bookmarks / Journal */}
        <div className={styles.chTabs}>
          <button
            className={`${styles.chTab} ${activeTab === 'chapters' ? styles.chTabActive : ''}`}
            onClick={() => setActiveTab('chapters')}
          >
            Chapters
          </button>
          <button
            className={`${styles.chTab} ${activeTab === 'bookmarks' ? styles.chTabActive : ''}`}
            onClick={() => setActiveTab('bookmarks')}
          >
            Bookmarks{bookmarks.length > 0 ? ` (${bookmarks.length})` : ''}
          </button>
          <button
            className={`${styles.chTab} ${activeTab === 'journal' ? styles.chTabActive : ''}`}
            onClick={() => setActiveTab('journal')}
          >
            Journal
          </button>
        </div>

        {activeTab === 'chapters' && (
          <div className={styles.chListWrap}>
            {/* Vertical spine progress */}
            <div className={styles.chSpine}>
              <div className={styles.chSpineFill} style={{ height: `${spinePercent}%` }} />
            </div>

            <ol className={styles.chList}>
              {chapters.map((ch) => (
                <li key={ch.id}>
                  <button
                    className={`${styles.chBtn} ${ch.number === currentChapter ? styles.chBtnActive : ''}`}
                    onClick={() => {
                      goChapter(ch.number)
                      onClose()
                    }}
                  >
                    <span className={styles.chNum}>{ch.number}</span>
                    <span className={styles.chTitle}>
                      {ch.title || `Chapter ${ch.number}`}
                      {ch.number === currentChapter && (
                        <span className={styles.chProgress}>
                          <span className={styles.chProgressFill} style={{ width: '100%' }} />
                        </span>
                      )}
                    </span>
                    {bookmarkedChapters.has(ch.number) && (
                      <svg width="14" height="14" viewBox="0 0 16 16" fill="var(--pm-color-accent)" stroke="none" style={{ flexShrink: 0, marginLeft: 'auto' }} aria-label="Bookmarked">
                        <path d="M3 2.5A1.5 1.5 0 0 1 4.5 1h7A1.5 1.5 0 0 1 13 2.5V15l-5-3.5L3 15V2.5z" />
                      </svg>
                    )}
                  </button>
                </li>
              ))}
            </ol>
          </div>
        )}

        {activeTab === 'bookmarks' && (
          <div className={styles.chListWrap}>
            {bookmarks.length === 0 ? (
              <p className={styles.chHint}>No bookmarks yet. Tap the bookmark icon in the top bar to save your place.</p>
            ) : (
              <ol className={styles.chList}>
                {bookmarks.map((bm) => (
                  <li key={bm.id}>
                    <button
                      className={`${styles.chBtn} ${bm.chapter_num === currentChapter ? styles.chBtnActive : ''}`}
                      onClick={() => {
                        if (bm.page_number) goPage(bm.page_number)
                        else goChapter(bm.chapter_num)
                        onClose()
                      }}
                    >
                      <svg width="14" height="14" viewBox="0 0 16 16" fill="var(--pm-color-accent)" stroke="none" style={{ flexShrink: 0 }}>
                        <path d="M3 2.5A1.5 1.5 0 0 1 4.5 1h7A1.5 1.5 0 0 1 13 2.5V15l-5-3.5L3 15V2.5z" />
                      </svg>
                      <span className={styles.chTitle}>
                        {bm.label || `Chapter ${bm.chapter_num}`}
                      </span>
                      <button
                        className={styles.chCloseBtn}
                        onClick={(e) => {
                          e.stopPropagation()
                          deleteBookmark(bookId, bm.id).then(() => {
                            setBookmarks((prev) => prev.filter((b) => b.id !== bm.id))
                          })
                        }}
                        aria-label="Remove bookmark"
                        style={{ marginLeft: 'auto', padding: '0.125rem' }}
                      >
                        <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                          <line x1="4" y1="4" x2="12" y2="12" /><line x1="12" y1="4" x2="4" y2="12" />
                        </svg>
                      </button>
                    </button>
                  </li>
                ))}
              </ol>
            )}
          </div>
        )}

        {activeTab === 'journal' && (
          <div className={styles.chListWrap} style={{ padding: '0 1rem' }}>
            {highlights.length === 0 && annotations.length === 0 ? (
              <p className={styles.chHint}>Your journal is empty. Highlight text or add notes to see them here.</p>
            ) : (
              <div className={styles.journalList}>
                {/* Interleave highlights and annotations (sorting by ID assuming roughly chronological) */}
                {[
                  ...highlights.map(h => ({ ...h, type: 'highlight', key: `h_${h.id}` })),
                  ...annotations.map(a => ({ ...a, type: 'annotation', key: `a_${a.id}` }))
                ].sort((a, b) => b.id - a.id).map(item => (
                  <div key={item.key} className={styles.journalItem}>
                    {item.type === 'highlight' ? (
                      <>
                        <div className={styles.journalBadge} style={{ backgroundColor: `var(--pm-color-highlight-${item.color})` }}>
                          {item.color === 'yellow' ? 'Quote' : item.color === 'green' ? 'Vocab' : 'Visualize'}
                        </div>
                        <blockquote className={styles.journalQuote}>"{item.selected_text}"</blockquote>
                        {item.note && <p className={styles.journalNote}>{item.note}</p>}
                      </>
                    ) : (
                      <>
                        {item.emojis?.length > 0 && (
                          <div className={styles.journalEmojis}>{item.emojis.join(' ')}</div>
                        )}
                        {item.note_text && <p className={styles.journalNote}>{item.note_text}</p>}
                      </>
                    )}
                    <span className={styles.journalMeta}>Chapter {item.chapter_num || item.chapter_id}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </nav>
    </>
  )
}
