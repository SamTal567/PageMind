import { lazy, Suspense } from 'react'
import Find from './Find'
import Lab from '../Lab'
import './workspace.css'
const Original = lazy(() => import('./Original'))
import { useEffect, useState, useRef, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useBookStore, useReaderStore, useUiStore, useRsvpStore } from '../../store'
import { useReader } from '../../hooks/useReader'
import { useHighlight } from '../../hooks/useHighlight'
import { listChapters } from '../../api/chapters'
import { createBookmark, deleteBookmark, checkBookmark } from '../../api/bookmarks'
import { useChapterData } from '../../hooks/useChapterData'
import ChapterSidebar from './ChapterSidebar'
import DisplaySettings from './DisplaySettings'
import HighlightMenu from './HighlightMenu'
import DictionaryPopup from './DictionaryPopup'
import VisualizerResult from './VisualizerResult'
import { useChapterVisuals } from '../../hooks/useChapterVisuals'
import { useHighlights } from '../../hooks/useHighlights.jsx'
import { useAnnotations } from '../../hooks/useAnnotations'
import Annotations from '../Annotations'
import Journal from '../Annotations/Journal'
import RSVP from '../RSVP'
import Chatbot from '../Chatbot'
import WordDeck from '../WordDeck'
import SlangDeck from '../SlangDeck'
import Quiz from '../Quiz'
import Gallery from '../Gallery'
import ReaderHeader from './ReaderHeader'
import ReaderContent from './ReaderContent'
import ReaderFooter from './ReaderFooter'
import { pdfPosition, readSavedChapter, saveCurrentChapter } from '../../utils/readerContent'
import styles from './Reader.module.css'

export default function Reader() {
  const { bookId } = useParams()
  return <BookReader key={bookId} bookId={bookId} />
}

function BookReader({ bookId }) {
  const navigate = useNavigate()
  const { currentBook, setCurrentBook, isLoading, error } = useBookStore()
  const { isSidebarOpen, toggleSidebar, currentChapter, readingMode, setCurrentChapter, setReadingMode } = useReaderStore()
  const { isChatOpen, isWordDeckOpen, toggleWordDeck, activeModal, modalPayload, openModal, closeModal } = useUiStore()
  const { loadWords, openOverlay } = useRsvpStore()
  
  const { containerRef } = useReader(bookId)
  const { selection } = useHighlight()
  const { visualMap } = useChapterVisuals(bookId, currentChapter)
  const { highlights, refresh: refreshHighlights } = useHighlights(bookId, currentChapter)
  const { annotationMap, refresh: refreshAnnotations } = useAnnotations(bookId)

  // React Query for chapter data
  const { data: chapterData, isLoading: chapterLoading, isError: chapterFailed, refetch: retryChapter } = useChapterData(bookId, currentChapter, readingMode)
  const chapterText = chapterData?.raw_text || null
  const chapterParagraphs = chapterData?.paragraphs || []
  const chapterBlocks = chapterData?.content_blocks || []
  const chapterTitle = chapterData?.title || `Chapter ${currentChapter}`
  const wordCount = chapterText ? chapterText.split(/\s+/).length : 0
  const minutesLeft = Math.max(1, Math.ceil(wordCount / 250))

  const [totalChapters, setTotalChapters] = useState(0)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [isBookmarked, setIsBookmarked] = useState(false)
  const [currentBookmarkId, setCurrentBookmarkId] = useState(null)

  const [isSlangOpen, setIsSlangOpen] = useState(false)
  const [isQuizOpen, setIsQuizOpen] = useState(false)
  const [isGalleryOpen, setIsGalleryOpen] = useState(false)
  const [isJournalOpen, setIsJournalOpen] = useState(false)
  
  const addToast = useUiStore((s) => s.addToast)

  const lastScrollY = useRef(0)
  const [toolbarHidden, setToolbarHidden] = useState(false)
  const restoringChapterRef = useRef(null)

  const [chapters,setChapters] = useState([])
  const [page,setPage] = useState(() => pdfPosition(localStorage, bookId)?.page ?? null)
  const [pageCount,setPageCount] = useState(0)
  useEffect(() => {
    const key = 'pm_pdf_resume_' + bookId
    if (!page) localStorage.removeItem(key)
    else if (pageCount && page <= pageCount) localStorage.setItem(key, JSON.stringify({page, total:pageCount}))
  }, [page, pageCount, bookId])
  const [find,setFind] = useState(false)
  const [jump,setJump] = useState(0)
  const isEpub = currentBook?.format === 'epub'
  const pdf = !isEpub && page !== null
  function goPage(n) {
    if (isEpub) return
    if (!Number.isInteger(n) || n<1) return
    const match = chapters.filter(c=>c.start_page<=n).at(-1)
    if (match) setCurrentChapter(match.number)
    setPage(n)
    localStorage.setItem('pm_pdf_'+bookId,String(n))
    setFind(false)
  }
  function showPdf() {
    const saved = Number(localStorage.getItem('pm_pdf_'+bookId))
    const current = chapters.find(c=>c.number===currentChapter)
    const same = chapters.filter(c=>c.start_page<=saved).at(-1)?.number===currentChapter
    goPage(saved && same ? saved : current?.start_page || 1)
  }
  function goResult(hit,original) {
    if (original) return goPage(hit.page)
    sessionStorage.setItem('pm_scroll_'+bookId+'_'+hit.chapter,JSON.stringify({version:2,paraHash:hit.para_hash,paraIndex:hit.para_index}))
    setCurrentChapter(hit.chapter)
    setJump(n=>n+1)
    setPage(null)
    setFind(false)
  }
  // Toolbar auto-hide on scroll down
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    lastScrollY.current = el.scrollTop
    setToolbarHidden(false)
    const onScroll = () => {
      const y = el.scrollTop
      if (y > lastScrollY.current + 50) {
        setToolbarHidden(true)
      } else if (y < lastScrollY.current - 20) {
        setToolbarHidden(false)
      }
      lastScrollY.current = y
    }
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => el.removeEventListener('scroll', onScroll)
  }, [containerRef, pdf, jump, chapterLoading, currentChapter])

  useEffect(() => {
    if (selection?.text) {
      openModal('highlight-menu', selection)
    }
  }, [selection])

  // Load book & total chapters
  useEffect(() => {
    if (bookId) setCurrentBook(Number(bookId))
  }, [bookId, setCurrentBook])

  useEffect(() => {
    if (!bookId) return
    let active = true
    const restoredChapter = readSavedChapter(window.localStorage, bookId)
    restoringChapterRef.current = { bookId: String(bookId), chapter: restoredChapter }
    setCurrentChapter(restoredChapter)

    listChapters(bookId)
      .then((chs) => {
        if (!active) return
        setChapters(chs)
        setTotalChapters(chs.length)
        const boundedChapter = readSavedChapter(window.localStorage, bookId, chs.length)
        if (boundedChapter !== restoredChapter) {
          restoringChapterRef.current = { bookId: String(bookId), chapter: boundedChapter }
          setCurrentChapter(boundedChapter)
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [bookId, setCurrentChapter])

  useEffect(() => {
    if (!bookId) return
    const restoring = restoringChapterRef.current
    if (restoring?.bookId === String(bookId)) {
      if (currentChapter !== restoring.chapter) return
      restoringChapterRef.current = null
    }
    localStorage.setItem("pm_last_" + bookId, String(Date.now()))
    saveCurrentChapter(window.localStorage, bookId, currentChapter)
  }, [bookId, currentChapter])

  // Check bookmark status
  useEffect(() => {
    if (!bookId || !currentChapter) return
    checkBookmark(bookId, currentChapter)
      .then((data) => {
        setIsBookmarked(data.bookmarked)
        setCurrentBookmarkId(data.bookmark?.id || null)
      })
      .catch(() => setIsBookmarked(false))
  }, [bookId, currentChapter])

  async function toggleBookmark() {
    if (!bookId) return
    try {
      if (isBookmarked && currentBookmarkId) {
        await deleteBookmark(bookId, currentBookmarkId)
        setIsBookmarked(false)
        setCurrentBookmarkId(null)
        addToast('Bookmark removed', 'info')
      } else {
        const result = await createBookmark({
          bookId: Number(bookId),
          chapterNum: currentChapter,
          pageNumber: 0,
          label: chapterTitle,
        })
        setIsBookmarked(true)
        setCurrentBookmarkId(result.id)
        addToast('Bookmarked', 'success')
      }
    } catch {
      addToast('Failed to update bookmark', 'error')
    }
  }

  function handleRsvp() {
    if (!chapterText) return
    loadWords(chapterText)
    openOverlay()
  }

  if (isLoading) {
    return (
      <div className={styles.loading} role="status">
        <div className={styles.spinner} aria-hidden="true" />
        <p>Opening book…</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className={styles.error} role="alert">
        <p>Could not open book: {error}</p>
        <button onClick={() => navigate("/")}>Return to library</button>
      </div>
    )
  }

  if (currentBook?.id !== Number(bookId)) return null

  return (
    <div className={`${styles.layout} ${isChatOpen ? styles.chatOpen : ''}`}>
      <ChapterSidebar goPage={goPage} goChapter={number => {
        setCurrentChapter(number)
        setPage(null)
        setFind(false)
      }}
        bookId={bookId}
        bookTitle={currentBook.title}
        coverUrl={currentBook.cover_url}
        totalChapters={totalChapters}
        isOpen={isSidebarOpen}
        onClose={() => toggleSidebar()}
      />

      <div className={styles.readerArea}>
        <ReaderHeader
          chromeVisible={true}
          bookTitle={currentBook?.title}
          chapterTitle={chapterTitle}
          isBookmarked={isBookmarked}
          toggleBookmark={toggleBookmark}
          settingsOpen={settingsOpen}
          setSettingsOpen={setSettingsOpen}
          toggleSidebar={toggleSidebar}
          isSidebarOpen={isSidebarOpen}
          onOpenJournal={() => setIsJournalOpen(true)}
        />

        {isJournalOpen && (
          <Journal
            bookId={bookId}
            bookTitle={currentBook?.title}
            onClose={() => setIsJournalOpen(false)}
            onJumpToPara={(paraHash, chapter, paraIndex) => {
              const match = /^pdf-(\d+)-/.exec(paraHash)
              if (match && !isEpub) return goPage(Number(match[1]))
              goResult({chapter: chapter || currentChapter, para_hash: paraHash, para_index: paraIndex})
            }}
          />
        )}

        {isGalleryOpen && (
          <Gallery
            bookId={bookId}
            onClose={() => setIsGalleryOpen(false)}
          />
        )}

        <DisplaySettings
          isOpen={settingsOpen}
          onClose={() => setSettingsOpen(false)}
        />

        <nav className="pmStrip pmModes" aria-label="Reading workspace">
          <button onClick={()=>navigate('/')}>← Library</button>
          {!isEpub && <>
            <button aria-pressed={!pdf} onClick={()=>setPage(null)}>Reader</button>
            <button aria-pressed={pdf} onClick={showPdf}>PDF</button>
          </>}
          <button aria-expanded={find} onClick={()=>setFind(!find)}>Find</button>
          <button onClick={()=>setIsGalleryOpen(true)}>Wiki</button>
          <button onClick={()=>openModal('lab',{text:chapterText||''})}>Lab</button>
        </nav>
        {find && <Find key={currentChapter} bookId={bookId} chapter={currentChapter} go={goResult} close={()=>setFind(false)}/>}
        {activeModal==='lab' && <Lab bookId={bookId} chapter={currentChapter} text={modalPayload.text} close={closeModal}/>}
        {pdf ? <Suspense fallback={<p>Opening PDF…</p>}>
          <Original onPageCount={setPageCount} bookId={bookId} page={page} go={goPage} chapter={currentChapter} highlights={highlights} notes={annotationMap}/>
        </Suspense> : chapterFailed ? <div className={styles.error} role="alert">
          <p>Could not load chapter {currentChapter}.</p>
          <button onClick={() => retryChapter()}>Try again</button>
        </div> : <ReaderContent key={bookId + '-' + currentChapter + '-' + jump} onOpenPage={isEpub ? undefined : goPage}
          readingMode={readingMode}
          chapterLoading={chapterLoading}
          chapterText={chapterText}
          chapterParagraphs={chapterParagraphs}
          chapterBlocks={chapterBlocks}
          chapterTitle={chapterTitle}
          currentChapter={currentChapter}
          totalChapters={totalChapters}
          visualMap={visualMap}
          highlights={highlights}
          annotationMap={annotationMap}
          refreshAnnotations={refreshAnnotations}
          bookId={bookId}
          currentBook={currentBook}
          minutesLeft={minutesLeft}
          containerRef={containerRef}
        />}

        <ReaderFooter pdf={pdf}
          toolbarHidden={!pdf && toolbarHidden}
          currentChapter={currentChapter}
          totalChapters={totalChapters}
          minutesLeft={minutesLeft}
          handleRsvp={handleRsvp}
          onOpenSlang={() => setIsSlangOpen(true)}
          onOpenQuiz={() => setIsQuizOpen(true)}
          chapterText={chapterText}
        />

        <HighlightMenu bookId={bookId} onHighlightSaved={refreshHighlights} />
        <DictionaryPopup />
        <VisualizerResult />
        <RSVP />

        {isSlangOpen && (
          <SlangDeck
            bookId={bookId}
            chapterId={currentChapter}
            onClose={() => setIsSlangOpen(false)}
          />
        )}

        {isQuizOpen && (
          <Quiz
            bookId={bookId}
            chapterId={currentChapter}
            onClose={() => setIsQuizOpen(false)}
          />
        )}
        
        {activeModal === 'annotate' && (
          <>
            <div
              style={{
                position: 'fixed',
                inset: 0,
                zIndex: 300,
                background: 'var(--pm-color-overlay)',
                backdropFilter: 'blur(4px)',
                WebkitBackdropFilter: 'blur(4px)',
              }}
              onClick={closeModal}
              aria-hidden="true"
            />
            <div
              style={{
                position: 'fixed',
                top: '50%',
                left: '50%',
                transform: 'translate(-50%, -50%)',
                zIndex: 301,
                width: 'min(460px, calc(100vw - 2rem))',
                maxHeight: 'calc(100vh - 4rem)',
                overflowY: 'auto',
              }}
            >
              <Annotations 
                bookId={bookId} 
                chapterId={modalPayload?.chapterId || currentChapter}
                paraHash={modalPayload?.paraHash}
                passageText={modalPayload?.passageText || modalPayload?.text}
                existingNote={modalPayload?.noteText}
                existingEmojis={modalPayload?.emojis}
                onClose={closeModal}
                onSaved={refreshAnnotations}
              />
            </div>
          </>
        )}
      </div>

      <Chatbot key={bookId} bookId={bookId} />

      {isWordDeckOpen && (
        <aside className={styles.wordDeckPanel} aria-label="Word deck">
          <div className={styles.wordDeckHeader}>
            <span>Word Deck</span>
            <button onClick={toggleWordDeck} aria-label="Close word deck">
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                <line x1="4" y1="4" x2="12" y2="12" /><line x1="12" y1="4" x2="4" y2="12" />
              </svg>
            </button>
          </div>
          <WordDeck bookId={bookId} />
        </aside>
      )}
    </div>
  )
}
