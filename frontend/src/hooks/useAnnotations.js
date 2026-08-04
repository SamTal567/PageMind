import { useState, useEffect, useCallback } from 'react'
import { listAnnotations } from '../api/annotations'

/**
 * Fetches annotations for a book and provides a map of para_hash -> annotation.
 */
export function useAnnotations(bookId) {
  const [annotations, setAnnotations] = useState([])
  const [refreshToken, setRefreshToken] = useState(0)

  useEffect(() => {
    if (!bookId) return
    listAnnotations(bookId)
      .then(setAnnotations)
      .catch(() => setAnnotations([]))
  }, [bookId, refreshToken])

  const refresh = useCallback(() => setRefreshToken((t) => t + 1), [])

  // Build a map: para_hash -> annotation data
  const annotationMap = {}
  for (const ann of annotations) {
    annotationMap[ann.para_hash] = ann
  }

  return { annotations, annotationMap, refresh }
}
