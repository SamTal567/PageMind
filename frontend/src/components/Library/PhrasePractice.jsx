import { useEffect, useRef, useState } from 'react'
import { addPhrase, changePhrases, duePhrases, exportPhrases, recallClue, review, saveMessage } from '../../utils/phrases'
import styles from './PhrasePractice.module.css'

function download(deck) {
  const url = URL.createObjectURL(new Blob([exportPhrases(deck)], {type: 'text/markdown;charset=utf-8'}))
  const link = document.createElement('a')
  link.href = url
  link.download = 'PageMind-phrases.md'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function Recall({ item, source, finish }) {
  const [revealed, setRevealed] = useState(false)
  const [example, setExample] = useState(item.example || '')
  const sentence = useRef()
  useEffect(() => {
    if (revealed) sentence.current?.focus({preventScroll: true})
  }, [revealed])
  return <div className={styles.card}>
    <p className={styles.eyebrow}>{revealed ? 'Use it in your own words' : 'Recall the expression'}</p>
    <h3>{revealed ? item.label : recallClue(item)}</h3>
    {source && <p className={styles.source}>{source}{item.page ? ' · Page ' + item.page : item.chapter ? ' · Chapter ' + item.chapter : ''}</p>}
    {revealed ? <>
      <label>How would you say it to someone today?
        <textarea ref={sentence} maxLength={600} value={example} rows={2}
          onChange={e => setExample(e.target.value)} placeholder="Write an example or say it out loud" />
      </label>
      <div className={styles.actions}>
        <button onClick={() => finish(item, 'again', example)}>Try again in 10 min</button>
        <button onClick={() => finish(item, 'recall', example)}>I recalled it</button>
        <button className={styles.primary} onClick={() => finish(item, 'used', example)}>I used it in conversation</button>
      </div>
    </> : <>
      <p>Say the missing words out loud, then check your answer.</p>
      <button className={styles.primary} onClick={() => setRevealed(true)}>Reveal phrase</button>
    </>}
  </div>
}

export default function PhrasePractice({ deck, error, books, query }) {
  const [term, setTerm] = useState('')
  const [picked, setPicked] = useState(null)
  const [status, setStatus] = useState('')
  const [now, setNow] = useState(Date.now)
  const top = useRef()
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30000)
    return () => clearInterval(timer)
  }, [])
  const due = duePhrases(deck, now)
  const current = deck.find(item => item.label === picked) || due[0]
  const used = deck.filter(item => item.stage === 'Used independently').length
  const matches = deck.filter(item => (item.label + ' ' + (item.example || ''))
    .toLowerCase().includes(query.trim().toLowerCase()))
  const next = deck.length ? Math.min(...deck.map(item => item.due || 0)) : null
  const book = books.find(b => b.id === Number(current?.bookId))

  function start(label) {
    setPicked(label)
    setStatus('')
    top.current.focus({preventScroll: true})
    top.current.scrollIntoView({block: 'center'})
  }

  function finish(item, outcome, example) {
    const at = Date.now()
    const updated = review(item, outcome, example, at)
    const result = changePhrases(items => items.map(d => d.label === item.label ? updated : d))
    if (result.error) return setStatus(result.error)
    setPicked(null)
    setNow(at)
    setStatus('Saved. Next review ' + new Date(updated.due).toLocaleString(undefined,
      {month:'short', day:'numeric', hour:'numeric', minute:'2-digit'}) + '.')
    top.current.focus({preventScroll: true})
  }

  function save(e) {
    e.preventDefault()
    const result = addPhrase(term)
    if (result.changed) setTerm('')
    setStatus(saveMessage(result))
  }

  function remove(item) {
    if (!window.confirm('Remove this phrase and its practice history?')) return
    const result = changePhrases(items => items.filter(d => d.label !== item.label))
    setStatus(result.error || 'Phrase removed.')
  }

  if (error) return <p role="alert">{error}</p>
  return <section className={styles.practice} aria-label="Phrase practice">
    <div className={styles.spread} ref={top} tabIndex={-1}>
      {current ? <Recall key={current.label} item={current} source={book?.title} finish={finish} /> :
        <div className={styles.card}>
          <p className={styles.eyebrow}>{deck.length ? 'Review complete' : 'Your first phrase'}</p>
          <h3>{deck.length ? 'All caught up' : 'What would you like to say more often?'}</h3>
          {deck.length
            ? <p>Next review {new Date(next).toLocaleString()}. Pick any phrase below for another round.</p>
            : <p>Select text in a book and choose <strong>Save phrase</strong>, or type an expression below. You can practise here without AI credits.</p>}
        </div>}
      <aside>
        <h3>In conversation</h3>
        <p className={styles.total}>{used} <span>of {deck.length}</span></p>
        <p>phrases you’ve used in real life</p>
        <div className={styles.track}><div style={{width: (deck.length ? used / deck.length * 100 : 0) + '%'}} /></div>
        <p>{due.length} due for review</p>
        <small>Self-assessed · Saved in this browser</small>
      </aside>
    </div>

    <form className={styles.add} onSubmit={save}>
      <input value={term} maxLength={100} aria-label="New phrase" placeholder="Add a phrase, e.g. on the same page"
        onChange={e => setTerm(e.target.value)} required />
      <button>Add phrase</button>
    </form>
    <p role="status">{status}</p>

    {deck.length > 0 && <div className={styles.collection}>
      <details open={query.trim() ? true : undefined}>
        <summary>My phrases ({matches.length})</summary>
        {!matches.length && <p>No phrases match your search.</p>}
        {matches.map((item, index) => <article key={item.label + index}>
          <div>
            <small>{item.stage || 'Understood'} · {item.due > now ? 'Review ' + new Date(item.due).toLocaleDateString() : 'Due now'}</small>
            <h4>{item.label}</h4>
            {item.example && <p>{item.example}</p>}
          </div>
          <button onClick={() => start(item.label)}>Practise</button>
          <button aria-label={'Remove ' + item.label} onClick={() => remove(item)}>Remove</button>
        </article>)}
      </details>
      <button className={styles.export} onClick={() => download(deck)}>Export Markdown</button>
    </div>}
  </section>
}
