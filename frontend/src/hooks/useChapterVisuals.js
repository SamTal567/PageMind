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

  // ⏸️ Scene Visualizer paused — skip all visual fetching and return empty map.
  // To restore: remove this early return and uncomment the getChapterVisuals fetch below.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {}, [])

  return { visualMap: {}, generating: false }
}

