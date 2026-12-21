import { useEffect, useRef, useState } from 'react'
import client from '../../api/client'

function Excerpt({ text, query }) {
  const normalized = text.normalize()
  const start = normalized.toLowerCase().indexOf(query.toLowerCase())
  if (start < 0) return normalized
  const end = start + query.length
  return <>{normalized.slice(0, start)}<mark>{normalized.slice(start, end)}</mark>{normalized.slice(end)}</>
}

export default function Find({ bookId, chapter, go, close }) {
  const [term, setTerm] = useState('')
  const [limited, setLimited] = useState(false)
  const [hits, setHits] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef(null)
  const query = term.trim().normalize()

  useEffect(() => () => pending.current?.abort(), [])

  function clear() {
    pending.current?.abort()
    setError('')
    setHits(null)
    setBusy(false)
  }

  async function search(e) {
    e.preventDefault()
    clear()
    if ([...query].length < 2) return setError('Enter at least two characters.')
    const request = new AbortController()
    pending.current = request
    setBusy(true)
    try {
      const { data } = await client.get('/books/' + bookId + '/find', {
        params: { q: query, chapter: limited ? chapter : undefined }, signal: request.signal,
      })
      if (!request.signal.aborted) setHits(data)
    } catch (err) {
      if (!request.signal.aborted) setError(err.message)
    } finally {
      if (!request.signal.aborted) setBusy(false)
    }
  }

  return <section className="pmFind" aria-label="Book search" onKeyDown={e => {
    if (e.key === 'Escape') close()
  }}>
    <form onSubmit={search}>
      <input autoFocus type="search" value={term} aria-label="Search parsed text"
        placeholder="Find a word or phrase" maxLength={100}
        onChange={e => { clear(); setTerm(e.target.value) }} />
      <button disabled={busy}>Find</button>
      <button type="button" onClick={close}>Close</button>
    </form>
    <label><input type="checkbox" checked={limited}
      onChange={e => { clear(); setLimited(e.target.checked) }} /> Only chapter {chapter}</label>
    <small role="status">{error || (busy ? 'Searching…' : hits
      ? (hits.length === 0 ? 'No matches. Try a shorter phrase.' :
          (hits.length === 50 ? 'First 50 matches' : hits.length + (hits.length === 1 ? ' match' : ' matches')))
      : !limited && 'Whole book search includes unread chapters.')}</small>
    {hits?.map(hit => <article key={hit.chapter + '-' + hit.para_index}>
      <button onClick={() => go(hit)}>Chapter {hit.chapter} · ¶ {hit.para_index + 1}</button>
      {hit.page && <button onClick={() => go(hit, true)}>PDF p. {hit.page}</button>}
      <p><Excerpt text={hit.excerpt} query={query} /></p>
    </article>)}
  </section>
}
