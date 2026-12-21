import { useState, useEffect, useMemo } from 'react'
import { listAnnotations, deleteAnnotation } from '../../api/annotations'
import { useUiStore, useReaderStore } from '../../store'
import styles from './Journal.module.css'

export default function Journal({ bookId, bookTitle, onClose, onJumpToPara }) {
  const [annotations, setAnnotations] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedEmojiFilter, setSelectedEmojiFilter] = useState('all')
  const [selectedChapterFilter, setSelectedChapterFilter] = useState('all')

  const openModal = useUiStore((s) => s.openModal)
  const addToast = useUiStore((s) => s.addToast)
  const setCurrentChapter = useReaderStore((s) => s.setCurrentChapter)

  const fetchNotes = async () => {
    if (!bookId) return
    setIsLoading(true)
    try {
      const data = await listAnnotations(bookId)
      setAnnotations(data || [])
    } catch (err) {
      console.error('Failed to fetch annotations journal:', err)
      setAnnotations([])
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchNotes()
  }, [bookId])

  // Collect distinct chapters & emojis across all annotations
  const distinctChapters = useMemo(() => {
    const map = new Map()
    for (const a of annotations) {
      if (a.chapter_num) {
        map.set(a.chapter_num, a.chapter_title || `Chapter ${a.chapter_num}`)
      }
    }
    return Array.from(map.entries()).sort((a, b) => a[0] - b[0])
  }, [annotations])

  const distinctEmojis = useMemo(() => {
    const set = new Set()
    for (const a of annotations) {
      for (const e of a.emojis || []) {
        set.add(e)
      }
    }
    return Array.from(set)
  }, [annotations])

  // Filtered annotations
  const filteredAnnotations = useMemo(() => {
    return annotations.filter((item) => {
      // Emoji filter
      if (selectedEmojiFilter !== 'all') {
        if (!item.emojis || !item.emojis.includes(selectedEmojiFilter)) return false
      }

      // Chapter filter
      if (selectedChapterFilter !== 'all') {
        if (String(item.chapter_num) !== String(selectedChapterFilter)) return false
      }

      // Text search
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase()
        const matchNote = item.note_text?.toLowerCase().includes(q)
        const matchQuote = item.paragraph_text?.toLowerCase().includes(q)
        if (!matchNote && !matchQuote) return false
      }

      return true
    })
  }, [annotations, selectedEmojiFilter, selectedChapterFilter, searchQuery])

  // Jump to paragraph in Reader
  const handleJump = (item) => {
    if (item.chapter_num) {
      setCurrentChapter(item.chapter_num)
    }
    onClose?.()
    onJumpToPara?.(item.para_hash, item.chapter_num, item.paragraph_index)
  }

  // Edit annotation
  const handleEdit = (item) => {
    openModal('annotate', {
      paraHash: item.para_hash,
      passageText: item.paragraph_text,
      noteText: item.note_text,
      emojis: item.emojis,
      chapterId: item.chapter_num,
    })
  }

  // Delete annotation
  const handleDelete = async (e, item) => {
    e.stopPropagation()
    try {
      await deleteAnnotation(bookId, item.id)
      setAnnotations((prev) => prev.filter((a) => a.id !== item.id))
      addToast('Annotation deleted', 'info')
    } catch (err) {
      addToast(`Failed to delete: ${err.message}`, 'error')
    }
  }

  // Export to Markdown file
  const handleExportMarkdown = () => {
    if (annotations.length === 0) return

    let md = `# Reading Notes & Journal: ${bookTitle || 'Book'}\n\n`
    md += `*Exported from PageMind on ${new Date().toLocaleDateString()}*\n\n---\n\n`

    annotations.forEach((item, idx) => {
      const chapterLabel = item.chapter_title ? `Chapter ${item.chapter_num}: ${item.chapter_title}` : `Chapter ${item.chapter_num || '?'}`
      md += `### ${idx + 1}. ${chapterLabel}\n`
      if (item.emojis && item.emojis.length > 0) {
        md += `**Reactions:** ${item.emojis.join(' ')}\n\n`
      }
      if (item.paragraph_text) {
        md += `> "${item.paragraph_text.trim()}"\n\n`
      }
      if (item.note_text) {
        md += `**My Note:**\n${item.note_text.trim()}\n\n`
      }
      md += `*Saved: ${new Date(item.created_at).toLocaleDateString()}*\n\n---\n\n`
    })

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${(bookTitle || 'reading_notes').replace(/[^a-zA-Z0-9]/g, '_')}_journal.md`
    a.click()
    URL.revokeObjectURL(url)
    addToast('Journal exported to Markdown! 📥', 'success')
  }

  // Copy formatted notes to Clipboard for Notion / Obsidian
  const handleCopyToClipboard = async () => {
    if (annotations.length === 0) return

    let text = `# ${bookTitle || 'Book'} — Reading Notes\n\n`
    annotations.forEach((item) => {
      const emojis = item.emojis?.length ? ` ${item.emojis.join(' ')}` : ''
      text += `### Chapter ${item.chapter_num || ''}${emojis}\n`
      if (item.paragraph_text) text += `> ${item.paragraph_text.trim()}\n\n`
      if (item.note_text) text += `${item.note_text.trim()}\n\n`
    })

    try {
      await navigator.clipboard.writeText(text)
      addToast('Copied notes to clipboard for Notion/Obsidian! 📋', 'success')
    } catch {
      addToast('Failed to copy to clipboard', 'error')
    }
  }

  return (
    <>
      <div className={styles.backdrop} onClick={onClose} />
      <aside className={styles.drawer} role="dialog" aria-label="Reading Notes Journal">
        {/* Header */}
        <header className={styles.header}>
          <div className={styles.headerLeft}>
            <span className={styles.icon}>📓</span>
            <div>
              <h2 className={styles.title}>Reading Journal</h2>
              <span className={styles.subtitle}>
                {annotations.length} {annotations.length === 1 ? 'annotation' : 'annotations'} in {bookTitle || 'this book'}
              </span>
            </div>
          </div>

          <div className={styles.headerRight}>
            {annotations.length > 0 && (
              <>
                <button
                  type="button"
                  className={styles.headerActionBtn}
                  onClick={handleCopyToClipboard}
                  title="Copy for Notion / Obsidian"
                >
                  📋 Copy
                </button>
                <button
                  type="button"
                  className={styles.headerActionBtn}
                  onClick={handleExportMarkdown}
                  title="Download Markdown file"
                >
                  📥 Export .md
                </button>
              </>
            )}
            <button className={styles.closeBtn} onClick={onClose} aria-label="Close journal">
              ✕
            </button>
          </div>
        </header>

        {/* Search & Filter Bar */}
        <div className={styles.toolbar}>
          <div className={styles.searchWrap}>
            <span className={styles.searchIcon}>🔍</span>
            <input
              type="text"
              className={styles.searchInput}
              placeholder="Search notes & quotes..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery && (
              <button
                className={styles.clearSearchBtn}
                onClick={() => setSearchQuery('')}
              >
                ✕
              </button>
            )}
          </div>

          {/* Chapter Filter Selector */}
          {distinctChapters.length > 1 && (
            <select
              className={styles.chapterSelect}
              value={selectedChapterFilter}
              onChange={(e) => setSelectedChapterFilter(e.target.value)}
            >
              <option value="all">All Chapters ({annotations.length})</option>
              {distinctChapters.map(([chNum, chTitle]) => (
                <option key={chNum} value={chNum}>
                  Ch. {chNum}: {chTitle.length > 20 ? chTitle.slice(0, 20) + '…' : chTitle}
                </option>
              ))}
            </select>
          )}
        </div>

        {/* Emoji Filter Pills */}
        {distinctEmojis.length > 0 && (
          <div className={styles.emojiPills}>
            <button
              className={`${styles.emojiPill} ${selectedEmojiFilter === 'all' ? styles.emojiPillActive : ''}`}
              onClick={() => setSelectedEmojiFilter('all')}
            >
              All ({annotations.length})
            </button>
            {distinctEmojis.map((emoji) => {
              const count = annotations.filter((a) => a.emojis?.includes(emoji)).length
              return (
                <button
                  key={emoji}
                  className={`${styles.emojiPill} ${selectedEmojiFilter === emoji ? styles.emojiPillActive : ''}`}
                  onClick={() => setSelectedEmojiFilter(selectedEmojiFilter === emoji ? 'all' : emoji)}
                >
                  {emoji} <span>{count}</span>
                </button>
              )
            })}
          </div>
        )}

        {/* Journal Entries List */}
        <div className={styles.contentList}>
          {isLoading ? (
            <div className={styles.centerState}>
              <div className={styles.spinner} />
              <p>Loading your reading diary...</p>
            </div>
          ) : filteredAnnotations.length === 0 ? (
            <div className={styles.centerState}>
              <span style={{ fontSize: '32px' }}>📖</span>
              <p className={styles.emptyTitle}>
                {searchQuery || selectedEmojiFilter !== 'all' || selectedChapterFilter !== 'all'
                  ? 'No matching notes found'
                  : 'No annotations yet'}
              </p>
              <span className={styles.emptyDesc}>
                {searchQuery || selectedEmojiFilter !== 'all'
                  ? 'Try clearing your filters or search query.'
                  : 'Highlight any passage in the reader and click "Annotate" or right-click to capture your thoughts, quotes, and reactions!'}
              </span>
            </div>
          ) : (
            filteredAnnotations.map((item) => (
              <div
                key={item.id}
                className={styles.journalCard}
                onClick={() => handleJump(item)}
              >
                <div className={styles.cardHeader}>
                  <div className={styles.cardMeta}>
                    <span className={styles.chapterBadge}>
                      {item.chapter_title ? `Ch. ${item.chapter_num}: ${item.chapter_title}` : `Chapter ${item.chapter_num || '?'}`}
                    </span>
                    {item.created_at && (
                      <span className={styles.timestamp}>
                        {new Date(item.created_at).toLocaleDateString([], { month: 'short', day: 'numeric' })}
                      </span>
                    )}
                  </div>

                  <div className={styles.cardActions} onClick={(e) => e.stopPropagation()}>
                    <button
                      className={styles.cardActionBtn}
                      onClick={() => handleEdit(item)}
                      title="Edit Annotation"
                    >
                      ✏️ Edit
                    </button>
                    <button
                      className={styles.cardActionBtn}
                      onClick={(e) => handleDelete(e, item)}
                      title="Delete Annotation"
                    >
                      🗑️
                    </button>
                  </div>
                </div>

                {/* Quoted Paragraph Text */}
                {item.paragraph_text && (
                  <blockquote className={styles.quoteBlock}>
                    "{item.paragraph_text.length > 240 ? item.paragraph_text.slice(0, 240) + '…' : item.paragraph_text}"
                  </blockquote>
                )}

                {/* User Note */}
                {item.note_text && (
                  <div className={styles.userNote}>
                    {item.note_text}
                  </div>
                )}

                {/* Emoji Badges */}
                {item.emojis && item.emojis.length > 0 && (
                  <div className={styles.cardEmojis}>
                    {item.emojis.map((emoji, i) => (
                      <span key={i} className={styles.cardEmojiBadge}>{emoji}</span>
                    ))}
                  </div>
                )}

                <div className={styles.jumpHint}>
                  <span>Click to jump to passage →</span>
                </div>
              </div>
            ))
          )}
        </div>
      </aside>
    </>
  )
}
