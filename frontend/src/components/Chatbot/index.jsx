import { useState, useRef, useEffect } from 'react'
import { useUiStore, useBookStore, useReaderStore } from '../../store'
import { sendMessage, getChatHistory, deleteChatHistory } from '../../api/chat'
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

function formatMessageContent(content) {
  if (!content) return null
  const paragraphs = content.split(/\n\s*\n/)
  return paragraphs.map((para, pIdx) => {
    const lines = para.split('\n')
    return (
      <p key={pIdx} style={{ marginBottom: pIdx < paragraphs.length - 1 ? '0.65rem' : '0' }}>
        {lines.map((line, lIdx) => {
          // Format bold markers **text**
          const parts = line.split(/(\*\*[^*]+\*\*)/g)
          const formattedLine = parts.map((part, partIdx) => {
            if (part.startsWith('**') && part.endsWith('**')) {
              return <strong key={partIdx}>{part.slice(2, -2)}</strong>
            }
            return part
          })

          return (
            <span key={lIdx}>
              {formattedLine}
              {lIdx < lines.length - 1 && <br />}
            </span>
          )
        })}
      </p>
    )
  })
}

const QUICK_PROMPTS = [
  'Recap what I just read, citing the passages',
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
  const abortRef = useRef(null)   // abort in-flight chat requests on New Chat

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
            id: m.id ? String(m.id) : crypto.randomUUID(),
            role: m.role,
            content: m.content, sources: m.sources,
            time: m.created_at,
          })))
        } else {
          setMessages([])
        }
        setHistoryLoaded(true)
      })
      .catch(() => setHistoryLoaded(true))
  }, [isChatOpen, bookId, sessionId])

  async function handleNewChat() {
    // Abort any in-flight request so its reply doesn't land in the new session
    abortRef.current?.abort()
    abortRef.current = null
    const oldSession = sessionId
    const newSession = `session_${Date.now().toString(36)}`
    setSessionId(newSession)
    setMessages([])
    setIsLoading(false)
    setHistoryLoaded(false)
    try {
      if (bookId && oldSession) {
        await deleteChatHistory(bookId, oldSession)
      }
    } catch {
      // Ignore background cleanup error
    }
  }

  async function handleSend(textToSend) {
    const text = (textToSend || input).trim()
    if (!text || isLoading) return
    setInput('')
    const now = new Date().toISOString()
    setMessages((m) => [...m, { id: crypto.randomUUID(), role: 'user', content: text, time: now }])
    setIsLoading(true)
    const controller = new AbortController()
    abortRef.current = controller
    try {
      const reply = await sendMessage({
        bookId,
        sessionId,
        message: text,
        chapterNum: currentChapter,
        context: { pdf_page: Number(document.querySelector('[data-pdf-page]')?.dataset.pdfPage) || undefined,
          visible_hash: Array.from(document.querySelectorAll('[data-para-hash]'))
          .filter(el => el.getBoundingClientRect().bottom <= window.innerHeight - 36)
          .at(-1)?.dataset.paraHash },
        signal: controller.signal,
      })
      // Only update state if this request wasn't aborted (i.e. session didn't change)
      if (!controller.signal.aborted) {
        setMessages((m) => [...m, {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: reply.content, sources: reply.sources,
          time: new Date().toISOString(),
        }])
      }
    } catch (err) {
      if (err.name === 'AbortError' || err.name === 'CanceledError') return
      const errMsg = `Sorry, something went wrong: ${err.message}`
      setMessages((m) => [...m, {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: errMsg,
        time: new Date().toISOString(),
      }])
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false)
      }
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
        inert={isChatOpen ? undefined : ""}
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
                Ask about the story so far. {currentBook?.format !== 'epub' && 'In PDF mode, chat uses earlier pages only. '}Sending a question shares relevant excerpts with your AI provider and may use credits.
              </p>
            </div>
          )}
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`${styles.msg} ${styles[msg.role]}`}
            >
              <div>{formatMessageContent(msg.content)}</div>
              {msg.sources?.map((source, i) => (
                <details key={i} style={{marginTop:8,fontSize:'0.86em'}}>
                  <summary style={{cursor:'pointer'}}>[{i+1}] Chapter {source.chapter}{source.page ? ' · p. '+source.page : ''}</summary>
                  <blockquote>{source.text}</blockquote>
                  <button onClick={() => {
                    localStorage.removeItem('pm_pdf_resume_'+bookId)
                    sessionStorage.setItem('pm_scroll_'+bookId+'_'+source.chapter,
                      JSON.stringify({version:2, paraHash:source.para_hash}))
                    localStorage.setItem('pm_chapter_'+bookId, source.chapter)
                    location.reload()
                  }}>Go to passage ↗</button>
                </details>
              ))}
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

