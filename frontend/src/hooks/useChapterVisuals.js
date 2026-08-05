import { useState, useEffect, useRef } from 'react'
import { getChapterVisuals, suggestVisuals } from '../api/visuals'

/**
 * Fetches cached visuals first (instant), then triggers generation in background.
 * Returns a map of para_index → {image_url, prompt} for inline rendering.
 */
export function useChapterVisuals(bookId, chapterNum) {
  const [visualMap, setVisualMap] = useState({}) // { [key]: { image_url, prompt, mode, is_auto } }
  const [generating, setGenerating] = useState(false)
  const requestedRef = useRef(null)

  useEffect(() => {
    if (!bookId || !chapterNum) return

    const key = `${bookId}-${chapterNum}`
    if (requestedRef.current === key) return
    requestedRef.current = key

    setVisualMap({})
    setGenerating(false)

    function mapImages(images) {
      const map = {}
      for (const img of images) {
        const item = {
          image_url: img.image_url,
          prompt: img.prompt,
          mode: img.mode || 'scene',
          para_hash: img.para_hash,
          is_auto: img.is_auto,
        }
        if (img.para_hash) map[img.para_hash] = item
        if (img.para_index !== undefined) map[img.para_index] = item
      }
      return map
    }

    // 1. Try cached visuals first
    getChapterVisuals(bookId, chapterNum)
      .then((data) => {
        const images = data?.images || []
        if (images.length > 0) {
          setVisualMap(mapImages(images))
        } else {
          // 2. No cache — trigger auto-scan & generation
          setGenerating(true)
          suggestVisuals(bookId, chapterNum)
            .then((result) => {
              const imgs = result?.images || []
              setVisualMap(mapImages(imgs))
            })
            .catch(() => {})
            .finally(() => setGenerating(false))
        }
      })
      .catch(() => {})
  }, [bookId, chapterNum])

  return { visualMap, generating }
}

