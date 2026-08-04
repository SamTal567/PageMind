import { useState, useEffect, useRef } from 'react'
import { getChapterVisuals, suggestVisuals } from '../api/visuals'

/**
 * Fetches cached visuals first (instant), then triggers generation in background.
 * Returns a map of para_index → {image_url, prompt} for inline rendering.
 */
export function useChapterVisuals(bookId, chapterNum) {
  const [visualMap, setVisualMap] = useState({}) // { [paraIndex]: { image_url, prompt } }
  const [generating, setGenerating] = useState(false)
  const requestedRef = useRef(null)

  useEffect(() => {
    if (!bookId || !chapterNum) return

    const key = `${bookId}-${chapterNum}`
    if (requestedRef.current === key) return
    requestedRef.current = key

    setVisualMap({})
    setGenerating(false)

    // 1. Try cached visuals first
    getChapterVisuals(bookId, chapterNum)
      .then((data) => {
        const images = data.images || []
        if (images.length > 0) {
          const map = {}
          for (const img of images) {
            map[img.para_index] = { image_url: img.image_url, prompt: img.prompt }
          }
          setVisualMap(map)
        } else {
          // 2. No cache — trigger generation
          setGenerating(true)
          suggestVisuals(bookId, chapterNum)
            .then((result) => {
              const imgs = result.images || []
              const map = {}
              for (const img of imgs) {
                map[img.para_index] = { image_url: img.image_url, prompt: img.prompt }
              }
              setVisualMap(map)
            })
            .catch((err) => {
              if (err?.response?.status === 429) {
                import('../store').then(({ useUiStore }) => {
                  useUiStore.getState().addToast('Gemini rate limit exceeded. Visuals will pause.', 'error')
                })
              }
            })
            .finally(() => setGenerating(false))
        }
      })
      .catch(() => {})
  }, [bookId, chapterNum])

  return { visualMap, generating }
}
