import React from 'react'
import { useReaderStore, useUiStore } from '../../store'
import ThemeToggle from './ThemeToggle'
import styles from './Reader.module.css'

// Inline icons for now to keep it simple, or we can extract them later
const IconMenu = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
    <line x1="2" y1="4" x2="14" y2="4"/><line x1="2" y1="8" x2="14" y2="8"/><line x1="2" y1="12" x2="14" y2="12"/>
  </svg>
)
const IconSettings = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
    <text x="1" y="12.5" fontSize="13" fontFamily="Georgia, serif" fontWeight="400">Aa</text>
  </svg>
)
const IconBookmark = ({ filled }) => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill={filled ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 2.5A1.5 1.5 0 0 1 4.5 1h7A1.5 1.5 0 0 1 13 2.5V15l-5-3.5L3 15V2.5z" />
  </svg>
)
const IconCards = () => (
  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <rect x="2" y="3" width="9" height="11" rx="1.5" />
    <path d="M5 1h8.5A1.5 1.5 0 0 1 15 2.5v9" />
  </svg>
)

export default function ReaderHeader({
  chromeVisible,
  bookTitle,
  chapterTitle,
  isBookmarked,
  toggleBookmark,
  settingsOpen,
  setSettingsOpen,
  toggleSidebar,
  isSidebarOpen,
  onOpenGallery,
  onOpenJournal,
}) {
  const { readingMode, setReadingMode } = useReaderStore()
  const toggleWordDeck = useUiStore((s) => s.toggleWordDeck)

  const headerText = bookTitle
    ? (chapterTitle ? `${bookTitle} — ${chapterTitle}` : bookTitle)
    : (chapterTitle || '')

  return (
    <header className={`${styles.topBar} ${chromeVisible ? '' : styles.topBarHidden}`}>
      <button
        className={styles.menuBtn}
        onClick={toggleSidebar}
        aria-label="Toggle chapter list"
        aria-expanded={isSidebarOpen}
      >
        <IconMenu />
      </button>
      <span className={styles.chapterIndicator} title={headerText}>{headerText}</span>
      <div className={styles.topBarRight}>
        <button
          className={styles.settingsBtn}
          onClick={onOpenJournal}
          aria-label="Reading Notes & Annotations Journal"
          title="Reading Notes & Annotations Journal"
          style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '13px' }}
        >
          📓 Journal
        </button>

        {/* 🌐 Wiki button — paused for dedicated future enhancement
        <button
          className={styles.settingsBtn}
          onClick={onOpenGallery}
          aria-label="Character & World Wiki Gallery"
          title="Character & World Wiki Gallery"
          style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '13px' }}
        >
          🌐 Wiki
        </button>
        */}
        <button
          className={styles.settingsBtn}
          onClick={toggleWordDeck}
          aria-label="Word Deck"
          title="Word Deck (W)"
        >
          <IconCards />
        </button>
        


        <button
          className={`${styles.settingsBtn} ${isBookmarked ? styles.bookmarkActive : ''}`}
          onClick={toggleBookmark}
          aria-label={isBookmarked ? 'Remove bookmark' : 'Bookmark this chapter'}
          aria-pressed={isBookmarked}
        >
          <IconBookmark filled={isBookmarked} />
        </button>
        <button
          className={styles.settingsBtn}
          onClick={() => setSettingsOpen(!settingsOpen)}
          aria-label="Display settings"
          aria-expanded={settingsOpen}
        >
          <IconSettings />
        </button>
        <ThemeToggle />
      </div>
    </header>
  )
}
