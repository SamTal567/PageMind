import { useState, useRef, useEffect } from 'react'
import { useUiStore, useBookStore, useReaderStore } from '../../store'
import { sendMessage, getChatHistory } from '../../api/chat'
import styles from './Chatbot.module.css'

/* SVG chat icon replaces emoji */
const IconChat = () => (
  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 4h14a1 1 0 011 1v8a1 1 0 01-1 1h-4l-3 3-3-3H3a1 1 0 01-1-1V5a1 1 0 011-1z"/>
    <line x1="6" y1="7.5" x2="14" y2="7.5"/><line x1="6" y1="10.5" x2="11" y2="10.5"/>
  </svg>
)

function formatTime(isoString) {
  if (!isoString) return ''
  try {
    const d = new Date(isoString)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

const QUICK_PROMPTS = [
  '📖 Explain this chapter',
  '🎭 Summarize key themes',
  '👥 Who are the main characters?',
  '💡 What is the main takeaway?'
]

export default function Chatbot({ bookId }) {
  const { isChatOpen, isWordDeckOpen, toggleChat } = useUiStore()
  const currentBook = useBookStore((s) => s.currentBook)
  const currentChapter = useReaderStore((s) => s.currentChapter)
  
  const [sessionId, setSessionId] = useState(() => {
    return localStorage.getItem(`pm_session_${bookId}`) || `session_${Date.now().toString(36)}`
  })
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [historyLoaded, setHistoryLoaded] = useState(false)
  const bottomRef = useRef(null)

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Save session ID
  useEffect(() => {
    if (bookId && sessionId) {
      localStorage.setItem(`pm_session_${bookId}`, sessionId)
    }
  }, [bookId, sessionId])

  // Load chat history on open
  useEffect(() => {
    if (!isChatOpen || !bookId) return
    getChatHistory(bookId, sessionId)
      .then((history) => {
        if (history?.length > 0) {
          setMessages(history.map((m) => ({
            role: m.role,
            content: m.content,
            time: m.created_at,
          })))
        } else {
          setMessages([])
        }
        setHistoryLoaded(true)
      })
      .catch(() => setHistoryLoaded(true))
  }, [isChatOpen, bookId, sessionId])

  function handleNewChat() {
    const newSession = `session_${Date.now().toString(36)}`
    setSessionId(newSession)
    setMessages([])
    setHistoryLoaded(false)
  }

  async function handleSend(textToSend) {
    const text = (textToSend || input).trim()
    if (!text || isLoading) return
    setInput('')
    const now = new Date().toISOString()
    setMessages((m) => [...m, { role: 'user', content: text, time: now }])
    setIsLoading(true)
    try {
      const reply = await sendMessage({
        bookId,
        sessionId,
        message: text,
        chapterNum: currentChapter,
      })
      setMessages((m) => [...m, {
        role: 'assistant',
        content: reply.content,
        time: new Date().toISOString(),
      }])
    } catch (err) {
      const errMsg = `Sorry, something went wrong: ${err.message}`
      setMessages((m) => [...m, {
        role: 'assistant',
        content: errMsg,
        time: new Date().toISOString(),
      }])
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <>
      {/* Float toggle button */}
      {!isWordDeckOpen && (
        <button
          className={styles.toggle}
          onClick={toggleChat}
          aria-label={isChatOpen ? 'Close reading companion' : 'Open reading companion'}
          aria-expanded={isChatOpen}
        >
          <IconChat />
        </button>
      )}

      {/* Sidebar panel */}
      <aside
        className={`${styles.sidebar} ${isChatOpen ? styles.open : ''}`}
        aria-label="Reading companion"
        aria-hidden={!isChatOpen}
      >
        <header className={styles.header}>
          <div className={styles.headerInfo}>
            <span className={styles.iconWrap}><IconChat /></span>
            <div>
              <p className={styles.name}>PageMind</p>
              <p className={styles.bookName}>{currentBook?.title ?? 'Reading companion'}</p>
            </div>
          </div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <button
              onClick={handleNewChat}
              title="Start a new chat session"
              className={styles.closeBtn}
              style={{ fontSize: '12px', padding: '4px 8px', width: 'auto' }}
            >
              + New Chat
            </button>
            <button onClick={toggleChat} aria-label="Close chat" className={styles.closeBtn}>✕</button>
          </div>
        </header>

        <div className={styles.messages} role="log" aria-live="polite" aria-label="Chat messages">
          {messages.length === 0 && !isLoading && (
            <div className={styles.emptyWrap}>
              <p className={styles.empty}>
                Ask me anything about what you're reading — characters, plot, words, themes.
              </p>
            </div>
          )}
          {messages.map((msg, i) => (
            <div
              key={i}
              className={`${styles.msg} ${styles[msg.role]}`}
            >
              <p>{msg.content}</p>
              {msg.time && (
                <span className={styles.timestamp}>{formatTime(msg.time)}</span>
              )}
            </div>
          ))}
          {isLoading && (
            <div className={`${styles.msg} ${styles.assistant}`} aria-label="Thinking…">
              <span className={styles.dots}>
                <span>.</span><span>.</span><span>.</span>
              </span>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick action chips */}
        <div className={styles.chipsContainer}>
          {QUICK_PROMPTS.map((promptText, idx) => (
            <button
              key={idx}
              className={styles.chip}
              disabled={isLoading}
              onClick={() => handleSend(promptText)}
            >
              {promptText}
            </button>
          ))}
        </div>

        <form
          className={styles.form}
          onSubmit={(e) => { e.preventDefault(); handleSend() }}
        >
          <input
            className={styles.input}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about the book…"
            aria-label="Message"
            disabled={isLoading}
          />
          <button
            type="submit"
            className={styles.sendBtn}
            disabled={isLoading || !input.trim()}
            aria-label="Send message"
          >
            →
          </button>
        </form>
      </aside>
    </>
  )
}

