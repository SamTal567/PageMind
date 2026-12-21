import Lab from '../Lab'
import PhrasePractice from './PhrasePractice'
import usePhrases from '../../hooks/usePhrases'
import { recallHistory } from '../../utils/pace'
import client from '../../api/client'
import { libraryPosition, readSavedChapter } from '../../utils/readerContent'
import { useEffect, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useBookStore } from '../../store'
import { uploadBook, deleteBook, updateBookMetadata } from '../../api/books'
import ThemeToggle from '../Reader/ThemeToggle'
import styles from './Library.module.css'

function hashTitle(title) {
  let h = 0
  for (let i = 0; i < title.length; i++) {
    h = ((h << 5) - h + title.charCodeAt(i)) | 0
  }
  return Math.abs(h)
}

function BookJacket({ title }) {
  const seed = hashTitle(title)
  return <div className={styles.jacket} data-binding={seed % 6} aria-hidden="true">
    <span>{title}</span>
    <svg viewBox="0 0 160 66" fill="none" stroke="currentColor" strokeWidth="0.85">
      <circle cx={seed % 2 ? 106 : 54} cy="23" r="13" fill="currentColor" />
      {Array.from({ length: 11 }, (_, i) => <path key={i}
        d={seed % 2 ? 'M-4 ' + (18+i*4) + ' Q38 ' + (7+i*3) + ' 81 ' + (36+i*4) + ' T164 ' + (26+i*3)
          : 'M-4 ' + (41+i*3) + ' Q44 ' + (56+i*4) + ' 81 ' + (33+i*4) + ' T164 ' + (20+i*3)} />)}
    </svg>
  </div>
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
  const editor = useRef(null)
  const { deck, error: phraseError } = usePhrases()
  const [editError, setEditError] = useState('')
  const [saving, setSaving] = useState(false)
  useEffect(() => {
    if (editingBook) editor.current?.showModal()
  }, [editingBook])

  useEffect(() => {
    fetchLibrary()
  }, [fetchLibrary])

  async function handleFileChange(e) {
    const file = e.target.files?.[0]
    if (!file || uploading) return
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
    setCopyError('')
    setEditError('')
    setEditingBook(book)
    setEditForm({ title: book.title, author: book.author || '' })
  }

  const [copying,setCopying] = useState(false)
  const [copyError,setCopyError] = useState('')
  async function rebuildCopy() {
    setCopying(true)
    setCopyError('')
    try {
      const {data} = await client.post('/books/'+editingBook.id+'/reader-copy', null, {timeout:0})
      addBookToLibrary(data)
      navigate('/read/'+data.id)
    } catch(e) { setCopyError(e.message) }
    finally { setCopying(false) }
  }

  async function handleSaveEdit() {
    if (!editingBook || saving) return
    if (!editForm.title.trim()) return setEditError('Enter a book title.')
    setSaving(true)
    try {
      const saved = await updateBookMetadata(editingBook.id, {
        title: editForm.title.trim(), author: editForm.author.trim(),
      })
      updateBookData(editingBook.id, saved)
      setEditingBook(null)
    } catch (err) {
      setEditError(err.message || 'Failed to update book')
    } finally {
      setSaving(false)
    }
  }

  const [lab,setLab] = useState(false)
  const [query, setQuery] = useState('')
  const [tab, setTab] = useState('Books')
  const [entries, setEntries] = useState([])
  const [noteError, setNoteError] = useState('')
  useEffect(() => {
    let live = true
    client.get('/notebook').then(({data}) => {
      if (live) { setEntries(data); setNoteError('') }
    }).catch(() => { if (live) setNoteError('Could not load saved entries.') })
    return () => { live = false }
  }, [library])
  const books = library.map(book => ({
    ...book,
    last: Number(localStorage.getItem('pm_last_'+book.id)) || Date.parse(book.last_read_at) || 0,
    progress_chapter: localStorage.getItem('pm_chapter_'+book.id)
      ? readSavedChapter(localStorage, book.id, book.chapters_count || Infinity) : book.progress_chapter
  })).map(book => ({...book, position: libraryPosition(localStorage, book)}))
  const match = value => value.toLowerCase().includes(query.trim().toLowerCase())
  const heroBook = tab === 'Books' && !query.trim() && books.filter(b => b.progress_chapter)
    .sort((a,b) => b.last - a.last)[0]
  const otherBooks = tab === 'Books' ? books.filter(b =>
    b.id !== heroBook?.id && match(b.title + ' ' + (b.author || ''))) : []
  const results = entries.filter(item => match(item.title + ' ' + item.body + ' ' + item.kind))
  const words = entries.filter(item => item.kind === 'Word')
  const due = words.filter(item => !item.due || Date.parse(item.due) <= Date.now()).length

  return (
    <main className={styles.library}>
      {/* Editorial Header */}
      <header className={styles.header}>
        <h1 className={styles.wordmark}>PageMind</h1>
        <div className={styles.headerRight}>
          <ThemeToggle />
          <label
            className={`${styles.uploadBtn} ${uploading ? styles.uploadBtnDisabled : ''}`}
            onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') {e.preventDefault(); fileRef.current?.click()} }}
            role="button"
            aria-label="Upload PDF or EPUB"
            tabIndex={0}
          >
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.epub,application/pdf,application/epub+zip"
              onChange={handleFileChange}
              className={styles.fileInput}
              aria-label="Upload a PDF or EPUB book"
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
                <span>Upload<span className={styles.uploadFormats}> PDF or EPUB</span></span>
              </>
            )}
          </label>
        </div>
      </header>

      <>
        <section className={styles.desk}>
          <div>
            <h2>{tab === 'Practice' ? 'Phrase practice' : tab === 'Books' ? 'My library' : tab === 'Activity' ? 'Reading activity' : 'My notebook'}</h2>
            {tab === 'Practice' ? <p>Recall a phrase, then try it in a real conversation.</p> :
              <p>{books.length} {books.length === 1 ? 'book' : 'books'} · {words.length} saved {words.length === 1 ? 'word' : 'words'} · {due} due for review</p>}
          </div>
          <input type="search" aria-label={'Search '+tab} value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder={tab === 'Practice' ? 'Search phrases and examples' : tab !== 'Notebook' ? 'Search by title or author' : 'Search notes, words and quotes'} />
        </section>
        <nav className={styles.tabs} aria-label="Library views">
          {['Books','Practice','Notebook','Activity'].map(label => <button key={label} aria-pressed={tab === label}
            onClick={() => {setTab(label); setQuery('')}}>{label}</button>)}
          <button onClick={()=>setLab(true)}>Lab</button>
        </nav>
        {tab === 'Practice' && <PhrasePractice deck={deck} error={phraseError} books={books} query={query}/>}
        {lab && <Lab close={()=>setLab(false)}/>}
        {tab === 'Activity' && <>
          <p>Recent RSVP recall checks · {recallHistory().slice(0,5).map(b=>b.wpm+' → '+b.next+' WPM').join(' / ')||'No attempts yet'}</p>
          <p>Estimated reading time on this device pauses after two idle minutes. Quiz scores include all saved attempts.</p>
          <section className={styles.notes}>
            {books.filter(b => match(b.title + ' ' + (b.author || ''))).map(b => (
              <article key={b.id}>
                <small>{Math.floor(Number(localStorage.getItem('pm_seconds_'+b.id) || 0)/60)} min · {b.quiz_attempts || 0} quiz attempts</small>
                <p>{b.title}</p>
                {b.quiz_possible > 0 && <div>Quiz score · {b.quiz_points} / {b.quiz_possible}</div>}
                <button onClick={() => navigate('/read/'+b.id)}>Open book ↗</button>
              </article>
            ))}
          </section>
        </>}
        {noteError && tab !== 'Practice' && <p role="alert">{noteError}</p>}
        {tab === 'Notebook' && <section className={styles.notes}>
          {results.map((item,i) => <article key={i}>
            <small>{item.kind} · {item.title}{item.chapter ? ' / Ch. '+item.chapter : ''}</small>
            <p>{item.body}</p>
            <button onClick={() => {
              localStorage.removeItem('pm_pdf_resume_'+item.book_id)
              if (item.chapter) localStorage.setItem('pm_chapter_'+item.book_id, item.chapter)
              navigate('/read/'+item.book_id)
            }}>Open {item.chapter ? 'chapter' : 'book'} ↗</button>
          </article>)}
          {!results.length && !noteError && <p>{query ? 'No matches found.' : 'Save a word, highlight or note while reading to see it here.'}</p>}
        </section>}
        {tab === 'Books' && query && !otherBooks.length && <p>No books match your search.</p>}
      </>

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

      {!isLoading && !error && tab === 'Books' && library.length === 0 && !uploading && (
        <div className={styles.empty}>
          <IconBookOpen />
          <h2 className={styles.emptyTitle}>Your library awaits</h2>
          <p className={styles.emptyHint}>
            Add a PDF or DRM-free EPUB to start reading.
          </p>
          <label className={styles.emptyCta} role="button" onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') {e.preventDefault(); fileRef.current?.click()} }} tabIndex={0}>
            <input
              type="file"
              accept=".pdf,.epub,application/pdf,application/epub+zip"
              onChange={handleFileChange}
              className={styles.fileInput}
              aria-label="Upload a PDF or EPUB book"
              disabled={uploading}
            />
            <IconPlus /> Add your first book
          </label>
        </div>
      )}

      {/* Hero Book Section (Cinematic Continue Reading) */}
      {heroBook && (
        <section className={styles.heroSection}>
          <div className={styles.heroBackground} aria-hidden="true" />
          <div className={styles.heroContent}>
            <div className={styles.heroCoverWrapper}>
              {heroBook.cover_url ? (
                <img src={heroBook.cover_url} alt="Cover" className={styles.heroCover} />
              ) : (
                <BookJacket title={heroBook.title} />
              )}
            </div>
            
            <div className={styles.heroInfo}>
              <span className={styles.heroLabel}>Currently Reading{heroBook.format === 'epub' && ' · EPUB'}</span>
              <h2 className={styles.heroTitle}>{heroBook.title}</h2>
              <p className={styles.heroAuthor}>{heroBook.author || 'Unknown Author'}</p>
              
              <div className={styles.heroProgress}>
                <span className={styles.heroChapter}>{heroBook.position.label}</span>
                <div className={styles.heroProgressBar}>
                  <div 
                    className={styles.heroProgressFill} 
                    style={{ width: `${heroBook.position.ratio * 100}%` }}
                  />
                </div>
              </div>

              <div className={styles.heroActions}>
                <button className={styles.heroReadBtn} onClick={() => navigate(`/read/${heroBook.id}`)}>
                  Continue Reading
                </button>
                <button 
                  className={styles.heroReadBtn} 
                  style={{ background: 'transparent', border: '1px solid var(--paper)' }}
                  onClick={(e) => handleEditClick(e, heroBook)}
                >
                  Edit details
                </button>
                <button className={styles.remove} onClick={e => handleDeleteBook(e,heroBook.id)}>Remove</button>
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
            {otherBooks.map((book) => {
              return (
                <article
                  key={book.id}
                  className={styles.card}
                >
                  <button className={styles.openBook} aria-label={'Read ' + book.title}
                    onClick={() => navigate('/read/' + book.id)} />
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
                      <BookJacket title={book.title} />
                    )}
                    <div className={styles.coverOverlay}>
                      <span className={styles.coverReadPill}>Open</span>
                    </div>
                  </div>
                  
                  <div className={styles.info}>
                    <h2 className={styles.bookTitle}>{book.title}</h2>
                    <p className={styles.bookAuthor}>{book.author || 'Unknown author'}{book.format === 'epub' && ' · EPUB'}</p>
                  </div>
                  
                  {book.progress_chapter > 0 && (
                    <div className={styles.cardProgress}>
                      <div
                        className={styles.cardProgressFill}
                        style={{ width: `${book.position.ratio * 100}%` }}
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
        <dialog ref={editor} className={styles.modalContent} aria-labelledby="edit-title"
          onCancel={e => { if (copying || saving) e.preventDefault(); else setEditingBook(null) }}>
            <h3 id="edit-title">Edit book details</h3>
            <div className={styles.inputGroup}>
              <label htmlFor="book-title">Title</label>
              <input id="book-title" required
                type="text" 
                value={editForm.title} 
                onChange={e => setEditForm({...editForm, title: e.target.value})} 
                autoFocus
              />
            </div>
            <div className={styles.inputGroup}>
              <label htmlFor="book-author">Author</label>
              <input id="book-author"
                type="text" 
                value={editForm.author} 
                onChange={e => setEditForm({...editForm, author: e.target.value})} 
              />
            </div>
            <details style={{marginBlock:16,lineHeight:1.6}}>
              <summary style={{cursor:'pointer'}}>Refresh reading layout</summary>
              <p>Rebuild the saved book as a separate book. Notes, progress and bookmarks stay with the original. No AI credits are used.</p>
              <button className={styles.cancelBtn} disabled={copying || saving} onClick={rebuildCopy}>
                {copying ? 'Rebuilding…' : 'Create reader copy'}
              </button>
              {copyError && <p role="alert">{copyError}</p>}
            </details>
            {editError && <p role="alert">{editError}</p>}
            <div className={styles.modalActions}>
              <button className={styles.cancelBtn} disabled={copying || saving} onClick={() => setEditingBook(null)}>Cancel</button>
              <button className={styles.saveBtn} disabled={copying || saving} onClick={handleSaveEdit}>{saving ? 'Saving…' : 'Save'}</button>
            </div>
        </dialog>
      )}
    </main>
  )
}
