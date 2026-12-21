import { useEffect, useState } from 'react'
import { PHRASES_KEY, readPhrases } from '../utils/phrases'

function snapshot() {
  try {
    return { deck: readPhrases(window.localStorage), error: '' }
  } catch {
    return { deck: [], error: 'Could not read saved phrases. Check browser storage. No data was replaced.' }
  }
}

export default function usePhrases() {
  const [data, setData] = useState(snapshot)
  useEffect(() => {
    const sync = e => {
      if (!e?.key || e.key === PHRASES_KEY) setData(snapshot())
    }
    window.addEventListener('storage', sync)
    window.addEventListener('pagemind-phrases', sync)
    return () => {
      window.removeEventListener('storage', sync)
      window.removeEventListener('pagemind-phrases', sync)
    }
  }, [])
  return data
}
