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
import { readSavedChapter, saveCurrentChapter } from '../../utils/readerContent'
import styles from './Reader.module.css'

export default function Reader() {
  const { bookId } = useParams()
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
  const { data: chapterData, isLoading: chapterLoading } = useChapterData(bookId, currentChapter, readingMode)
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

  // Auto-hide chrome (top bar + toolbar)
  const [chromeVisible, setChromeVisible] = useState(true)
  const chromeTimer = useRef(null)
  const lastScrollY = useRef(0)
  const [toolbarHidden, setToolbarHidden] = useState(false)
  const restoringChapterRef = useRef(null)

  const resetChromeTimer = useCallback(() => {
    setChromeVisible(true)
    clearTimeout(chromeTimer.current)
    chromeTimer.current = setTimeout(() => {
      if (!settingsOpen) setChromeVisible(false)
    }, 3000)
  }, [settingsOpen])

  // Clean up legacy PDF reading mode from localStorage
  useEffect(() => {
    if (readingMode === 'pdf') {
      setReadingMode('scroll')
    }
  }, [readingMode, setReadingMode])

  useEffect(() => {
    resetChromeTimer()
    const handler = () => resetChromeTimer()
    document.addEventListener('mousemove', handler)
    document.addEventListener('touchstart', handler)
    return () => {
      clearTimeout(chromeTimer.current)
      document.removeEventListener('mousemove', handler)
      document.removeEventListener('touchstart', handler)
    }
  }, [resetChromeTimer])

  useEffect(() => {
    if (settingsOpen) {
      setChromeVisible(true)
      clearTimeout(chromeTimer.current)
    }
  }, [settingsOpen])

  // Toolbar auto-hide on scroll down
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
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
  }, [containerRef])

  useEffect(() => {
    if (selection?.text) {
      openModal('highlight-menu', selection)
    }
  }, [selection?.text])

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
      </div>
    )
  }

  if (!currentBook) return null

  return (
    <div className={`${styles.layout} ${isChatOpen ? styles.chatOpen : ''}`}>
      <ChapterSidebar
        bookId={bookId}
        bookTitle={currentBook.title}
        coverUrl={currentBook.cover_url}
        totalChapters={totalChapters}
        isOpen={isSidebarOpen}
        onClose={() => toggleSidebar()}
      />

      <div className={styles.readerArea}>
        <ReaderHeader 
          chromeVisible={chromeVisible}
          bookTitle={currentBook?.title}
          chapterTitle={chapterTitle}
          isBookmarked={isBookmarked}
          toggleBookmark={toggleBookmark}
          settingsOpen={settingsOpen}
          setSettingsOpen={setSettingsOpen}
          toggleSidebar={toggleSidebar}
          isSidebarOpen={isSidebarOpen}
          onOpenGallery={() => setIsGalleryOpen(true)}
          onOpenJournal={() => setIsJournalOpen(true)}
        />

        {isJournalOpen && (
          <Journal
            bookId={bookId}
            bookTitle={currentBook?.title}
            onClose={() => setIsJournalOpen(false)}
            onJumpToPara={(paraHash) => {
              setTimeout(() => {
                const el = document.querySelector(`[data-para-hash="${paraHash}"]`)
                if (el) {
                  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
                }
              }, 150)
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

        <ReaderContent 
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
        />

        <ReaderFooter 
          toolbarHidden={toolbarHidden}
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

      <Chatbot bookId={bookId} />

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
