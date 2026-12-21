import { useCallback, useEffect, useState } from 'react'

/**
 * Handles text selection events in the reader.
 * Fires only on mouseup/touchend so the menu appears after the user
 * finishes selecting, not while they are still dragging.
 */
export function useHighlight() {
  const [selection, setSelection] = useState(null) // { text, range, x, y }

  const handlePointerUp = useCallback(() => {
    // Small delay lets the browser finalise the selection range
    setTimeout(() => {
      if (document.querySelector('dialog[open], [aria-label="Highlight options"]')) return
      const sel = window.getSelection()
      if (!sel || sel.isCollapsed || !sel.toString().trim()) {
        setSelection(null)
        return
      }
      const range = sel.getRangeAt(0)
      const rect = range.getBoundingClientRect()
      
      // Find the closest para-hash in the DOM tree
      let node = range.commonAncestorContainer
      if (node.nodeType === Node.TEXT_NODE) node = node.parentNode
      const page = node.closest('[data-pdf-page]')?.dataset.pdfPage
      if (!page && !node.closest('[data-reading-anchor]')) return
      const paraWrap = node.closest('[data-para-hash]')
      const paraHash = paraWrap ? paraWrap.getAttribute('data-para-hash') : null

      setSelection({
        text: sel.toString().trim(),
        paraHash, page,
        context: page
          ? node.closest('.textLayer')?.textContent || ''
          : node.closest('p, blockquote, h2, h3, dd, dt, pre, li')?.textContent || '',
        range,
        x: rect.left + rect.width / 2,
        y: rect.top,
      })
    }, 10)
  }, [])

  useEffect(() => {
    document.addEventListener('mouseup', handlePointerUp)
    document.addEventListener('touchend', handlePointerUp)
    return () => {
      document.removeEventListener('mouseup', handlePointerUp)
      document.removeEventListener('touchend', handlePointerUp)
    }
  }, [handlePointerUp])

  const clearSelection = useCallback(() => {
    setSelection(null)
    window.getSelection()?.removeAllRanges()
  }, [])

  return { selection, clearSelection }
}
