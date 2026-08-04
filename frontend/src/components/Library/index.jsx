import { useEffect, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useBookStore } from '../../store'
import { uploadBook, deleteBook, updateBookMetadata } from '../../api/books'
import ThemeToggle from '../Reader/ThemeToggle'
import styles from './Library.module.css'

/* 8 curated warm gradient pairs — hash title to pick one */
const GRADIENTS = [
  ['#8B4513', '#C4976A'], ['#2C3E50', '#4A6FA5'],
  ['#4A3728', '#8B7355'], ['#1B4332', '#52796F'],
  ['#3D0C02', '#B85C38'], ['#2D1B69', '#6B5CA5'],
  ['#4A1942', '#A05195'], ['#0D3B66', '#3A7CA5'],
]

function hashTitle(title) {
  let h = 0
  for (let i = 0; i < title.length; i++) {
    h = ((h << 5) - h + title.charCodeAt(i)) | 0
  }
  return Math.abs(h)
}

function getGradient(title) {
  const idx = hashTitle(title) % GRADIENTS.length
  return GRADIENTS[idx]
}

/* SVG icons */
const IconPlus = () => (
  <svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="8" y1="3" x2="8" y2="13"/><line x1="3" y1="8" x2="13" y2="8"/>
  </svg>
)

const IconTrash = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M10 11v6M14 11v6"/>
  </svg>
)

const IconBookOpen = () => (
  <svg width="64" height="64" viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round" style={{ opacity: 0.2 }}>
    <path d="M6 8c4-2 10-2 18 3v30c-8-5-14-5-18-3V8z"/>
    <path d="M42 8c-4-2-10-2-18 3v30c8-5 14-5 18-3V8z"/>
    <line x1="24" y1="11" x2="24" y2="41"/>
  </svg>
)

const IconEdit = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 20h9M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
  </svg>
)

export default function Library() {
  const navigate = useNavigate()
  const { library, isLoading, error, fetchLibrary, addBookToLibrary, removeBook, updateBookData } = useBookStore()
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadError, setUploadError] = useState(null)
  
  // Edit State
  const [editingBook, setEditingBook] = useState(null)
  const [editForm, setEditForm] = useState({ title: '', author: '' })
  
  const fileRef = useRef(null)

  useEffect(() => {
    fetchLibrary()
  }, [fetchLibrary])

  async function handleFileChange(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setUploadError(null)
    setUploadProgress(0)
    try {
      const book = await uploadBook(file, (pct) => setUploadProgress(pct))
      addBookToLibrary(book)
      navigate(`/read/${book.id}`)
    } catch (err) {
      setUploadError(err.message || 'Upload failed. Is the backend running on port 8000?')
    } finally {
      setUploading(false)
      setUploadProgress(0)
      e.target.value = ''
    }
  }

  async function handleDeleteBook(e, bookId) {
    e.stopPropagation()
    if (!window.confirm('Are you sure you want to delete this book? This action cannot be undone.')) {
      return
    }
    try {
      await deleteBook(bookId)
      removeBook(bookId)
    } catch (err) {
      setUploadError(err.message || 'Failed to delete book')
    }
  }

  function handleEditClick(e, book) {
    e.stopPropagation()
    setEditingBook(book)
    setEditForm({ title: book.title, author: book.author || '' })
  }

  async function handleSaveEdit() {
    if (!editingBook) return
    try {
      await updateBookMetadata(editingBook.id, editForm)
      updateBookData(editingBook.id, editForm)
      setEditingBook(null)
    } catch (err) {
      setUploadError(err.message || 'Failed to update book')
    }
  }

  const inProgressBooks = library.filter((b) => b.progress_chapter > 0)
  // The first in-progress book becomes our massive Hero
  const heroBook = inProgressBooks.length > 0 ? inProgressBooks[0] : null
  const otherBooks = library.filter(b => b.id !== heroBook?.id)

  return (
    <main className={styles.library}>
      {/* Editorial Header */}
      <header className={styles.header}>
        <h1 className={styles.wordmark}>PageMind</h1>
        <div className={styles.headerRight}>
          <ThemeToggle />
          <label
            className={`${styles.uploadBtn} ${uploading ? styles.uploadBtnDisabled : ''}`}
            role="button"
            tabIndex={0}
          >
            <input
              ref={fileRef}
              type="file"
              accept=".pdf"
              onChange={handleFileChange}
              className={styles.fileInput}
              aria-label="Upload a PDF book"
              disabled={uploading}
            />
            {uploading ? (
              <>
                <svg className={styles.uploadRing} width="18" height="18" viewBox="0 0 18 18">
                  <circle cx="9" cy="9" r="7" fill="none" stroke="currentColor" strokeWidth="2" opacity="0.2"/>
                  <circle
                    cx="9" cy="9" r="7" fill="none" stroke="currentColor" strokeWidth="2"
                    strokeDasharray={`${uploadProgress * 44 / 100} 44`}
                    strokeLinecap="round"
                    transform="rotate(-90 9 9)"
                  />
                </svg>
                Parsing…
              </>
            ) : (
              <>
                <IconPlus />
                Upload Book
              </>
            )}
          </label>
        </div>
      </header>

      {uploadError && (
        <div className={styles.uploadError} role="alert">
          <p>{uploadError}</p>
          <button onClick={() => setUploadError(null)} aria-label="Dismiss error">✕</button>
        </div>
      )}

      {isLoading && (
        <div className={styles.loading} role="status" aria-label="Loading library">
          <div className={styles.spinner} aria-hidden="true" />
          <p>Curating your library…</p>
        </div>
      )}

      {error && (
        <div className={styles.error} role="alert">
          <p>Could not load library: {error}</p>
          <button onClick={fetchLibrary} className={styles.retryBtn}>Try again</button>
        </div>
      )}

      {!isLoading && !error && library.length === 0 && !uploading && (
        <div className={styles.empty}>
          <IconBookOpen />
          <h2 className={styles.emptyTitle}>Your library awaits</h2>
          <p className={styles.emptyHint}>
            Upload a PDF document to begin your reading journey in a distraction-free environment.
          </p>
          <label className={styles.emptyCta} role="button" tabIndex={0}>
            <input
              type="file"
              accept=".pdf"
              onChange={handleFileChange}
              className={styles.fileInput}
              aria-label="Upload a PDF book"
            />
            <IconPlus /> Add your first book
          </label>
        </div>
      )}

      {/* Hero Book Section (Cinematic Continue Reading) */}
      {heroBook && (
        <section className={styles.heroSection}>
          <div className={styles.heroBackground}>
            {heroBook.cover_url ? (
              <div className={styles.heroBgImage} style={{ backgroundImage: `url(${heroBook.cover_url})` }} />
            ) : (
              <div className={styles.heroBgGradient} style={{ background: `linear-gradient(135deg, ${getGradient(heroBook.title)[0]}, ${getGradient(heroBook.title)[1]})` }} />
            )}
            <div className={styles.heroBgOverlay} />
          </div>
          
          <div className={styles.heroContent}>
            <div className={styles.heroCoverWrapper}>
              {heroBook.cover_url ? (
                <img src={heroBook.cover_url} alt="Cover" className={styles.heroCover} />
              ) : (
                <div className={styles.heroCoverFallback} style={{ background: `linear-gradient(145deg, ${getGradient(heroBook.title)[0]}, ${getGradient(heroBook.title)[1]})` }}>
                  <span>{heroBook.title}</span>
                </div>
              )}
            </div>
            
            <div className={styles.heroInfo}>
              <span className={styles.heroLabel}>Currently Reading</span>
              <h2 className={styles.heroTitle}>{heroBook.title}</h2>
              <p className={styles.heroAuthor}>{heroBook.author || 'Unknown Author'}</p>
              
              <div className={styles.heroProgress}>
                <span className={styles.heroChapter}>Chapter {heroBook.progress_chapter}</span>
                <div className={styles.heroProgressBar}>
                  <div 
                    className={styles.heroProgressFill} 
                    style={{ width: `${Math.min(100, (heroBook.progress_chapter / (heroBook.chapters_count || 20)) * 100)}%` }} 
                  />
                </div>
              </div>

              <div className={styles.heroActions}>
                <button className={styles.heroReadBtn} onClick={() => navigate(`/read/${heroBook.id}`)}>
                  Continue Reading
                </button>
                <button 
                  className={styles.heroReadBtn} 
                  style={{ background: 'transparent', border: '1px solid var(--pm-color-border)', color: 'var(--pm-color-text-primary)' }}
                  onClick={(e) => handleEditClick(e, heroBook)}
                >
                  Edit Details
                </button>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Rest of the Library Grid */}
      {otherBooks.length > 0 && (
        <section className={styles.gridSection}>
          <h3 className={styles.gridSectionTitle}>Collection</h3>
          <div className={styles.grid}>
            {otherBooks.map((book, idx) => {
              const [c1, c2] = getGradient(book.title)
              return (
                <article
                  key={book.id}
                  className={styles.card}
                  onClick={() => navigate(`/read/${book.id}`)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => e.key === 'Enter' && navigate(`/read/${book.id}`)}
                  style={{ animationDelay: `${idx * 0.05}s` }}
                >
                  <button 
                    className={styles.deleteBtn} 
                    onClick={(e) => handleDeleteBook(e, book.id)}
                    aria-label="Delete book"
                    title="Delete book"
                  >
                    <IconTrash />
                  </button>
                  <button 
                    className={styles.editBtn} 
                    onClick={(e) => handleEditClick(e, book)}
                    aria-label="Edit book"
                    title="Edit book"
                  >
                    <IconEdit />
                  </button>
                  
                  <div className={styles.cover}>
                    {book.cover_url ? (
                      <img src={book.cover_url} alt={`Cover of ${book.title}`} />
                    ) : (
                      <div
                        className={styles.coverGradient}
                        style={{ background: `linear-gradient(145deg, ${c1}, ${c2})` }}
                      >
                        <span className={styles.coverText}>{book.title}</span>
                      </div>
                    )}
                    <div className={styles.coverOverlay}>
                      <span className={styles.coverReadPill}>Open</span>
                    </div>
                  </div>
                  
                  <div className={styles.info}>
                    <h2 className={styles.bookTitle}>{book.title}</h2>
                    <p className={styles.bookAuthor}>{book.author || 'Unknown author'}</p>
                  </div>
                  
                  {book.progress_chapter > 0 && (
                    <div className={styles.cardProgress}>
                      <div
                        className={styles.cardProgressFill}
                        style={{ width: `${Math.min(100, (book.progress_chapter / (book.chapters_count || 20)) * 100)}%` }}
                      />
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        </section>
      )}

      {/* Edit Modal */}
      {editingBook && (
        <div className={styles.modalOverlay} onClick={() => setEditingBook(null)}>
          <div className={styles.modalContent} onClick={e => e.stopPropagation()}>
            <h3>Edit Book Details</h3>
            <div className={styles.inputGroup}>
              <label>Title</label>
              <input 
                type="text" 
                value={editForm.title} 
                onChange={e => setEditForm({...editForm, title: e.target.value})} 
                autoFocus
              />
            </div>
            <div className={styles.inputGroup}>
              <label>Author</label>
              <input 
                type="text" 
                value={editForm.author} 
                onChange={e => setEditForm({...editForm, author: e.target.value})} 
              />
            </div>
            <div className={styles.modalActions}>
              <button className={styles.cancelBtn} onClick={() => setEditingBook(null)}>Cancel</button>
              <button className={styles.saveBtn} onClick={handleSaveEdit}>Save</button>
            </div>
          </div>
        </div>
      )}
    </main>
  )
}
