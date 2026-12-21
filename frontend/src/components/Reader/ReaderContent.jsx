import React, { useEffect, useLayoutEffect } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'

import InlineVisual from './InlineVisual'
import PdfMediaBlock from './PdfMediaBlock'
import StructuredTextBlock from './StructuredTextBlock'
import { useReaderStore } from '../../store'
import {
  estimateContentBlockSize,
  getReadingAnchors,
  getContentBlockKey,
  resolveReadingPosition,
  serializeReadingPosition,
} from '../../utils/readerContent'
import styles from './Reader.module.css'

export default function ReaderContent({
  readingMode,
  chapterLoading,
  chapterText,
  chapterParagraphs = [],
  chapterBlocks = [],
  chapterTitle,
  currentChapter,
  totalChapters,
  visualMap,
  highlights,
  annotationMap,
  refreshAnnotations,
  bookId,
  currentBook,
  minutesLeft,
  containerRef,
  onOpenPage,
}) {
  const { setCurrentChapter } = useReaderStore()

  // Old pixel-based scroll logic removed. New virtualizer index logic placed below.

  const blocksToRender = chapterBlocks.length > 0
    ? chapterBlocks
    : chapterParagraphs.length > 0
      ? chapterParagraphs.map((paragraph) => ({ type: 'paragraph', ...paragraph }))
      : chapterText
      ? chapterText
          .split(/\n{2,}/)
          .map((p) => p.replace(/\n/g, ' ').replace(/\s{2,}/g, ' ').trim())
          .filter(Boolean)
          .map((text, i) => ({
            type: 'paragraph',
            para_index: i,
            para_hash: `fallback_${currentChapter}_${i}`,
            text
          }))
      : []

  const virtualizer = useVirtualizer({
    count: blocksToRender.length,
    getScrollElement: () => containerRef.current,
    getItemKey: (index) => getContentBlockKey(blocksToRender[index], index),
    estimateSize: (index) => estimateContentBlockSize(blocksToRender[index]),
    overscan: 5,
  })

  // Track and restore scroll position using virtualizer index
  // 1. Restore on initial load of the chapter
  useEffect(() => {
    if (chapterLoading || !chapterText || !virtualizer) return

    const scrollKey = `pm_scroll_${bookId}_${currentChapter}`
    const jump = sessionStorage.getItem(scrollKey)
    const saved = jump || localStorage.getItem(scrollKey)
    const resolved = resolveReadingPosition(saved, blocksToRender)
    if (resolved === null) return
    let frame
    let cleanup
    let attempts = 0
    const align = () => {
      const el = containerRef.current
      if (!el) return
      const row = el.querySelector('[data-index="' + resolved.blockIndex + '"]')
      if (!row) {
        if (++attempts < 8) frame = requestAnimationFrame(align)
        return
      }
      const targets = [...row.querySelectorAll('[data-reading-anchor]')]
      const position = saved.startsWith('{') ? JSON.parse(saved) : null
      const anchor = targets.find(node => node.dataset.paraHash === resolved.childHash &&
        node.dataset.paraIndex === String(position?.paraIndex)) ||
        targets.find(node => node.dataset.paraHash === resolved.childHash) || row
      const offset = anchor.getBoundingClientRect().top - el.getBoundingClientRect().top
      if (Number.isFinite(offset)) el.scrollTop += offset - 16
      if (jump) {
        sessionStorage.removeItem(scrollKey)
        anchor.dataset.jumpTarget = 'true'
        cleanup = setTimeout(() => delete anchor.dataset.jumpTarget, 3500)
      }
    }
    frame = requestAnimationFrame(() => {
      virtualizer.scrollToIndex(resolved.blockIndex, { align: 'start' })
      frame = requestAnimationFrame(align)
    })
    return () => {
      cancelAnimationFrame(frame)
      clearTimeout(cleanup)
    }
  }, [bookId, currentChapter, chapterLoading, chapterText, chapterBlocks, chapterParagraphs, virtualizer])

  // Read the actual visible anchor. The virtual list starts below a variable
  // title and can contain media or multiple paragraphs per row.
  useLayoutEffect(() => {
    const el = containerRef.current
    if (!el || chapterLoading || !chapterText) return
    const key = 'pm_scroll_' + bookId + '_' + currentChapter
    let timer
    const save = () => {
      if (!timer) return
      clearTimeout(timer)
      timer = null
      if (el.scrollTop <= 1) {
        localStorage.removeItem(key)
        return
      }
      const bounds = el.getBoundingClientRect()
      const visible = Array.from(el.querySelectorAll('[data-reading-anchor]')).find(node => {
        const rect = node.getBoundingClientRect()
        return rect.bottom > bounds.top + 3 && rect.top < bounds.bottom
      })
      if (!visible) return
      const index = Number(visible.closest('[data-index]')?.dataset.index)
      const items = getReadingAnchors(blocksToRender[index])
      const anchor = items.find(item => item.index === Number(visible.dataset.paraIndex)) ??
        items.find(item => item.para_hash === visible.dataset.paraHash)
      const fraction = el.scrollTop / Math.max(1, el.scrollHeight - el.clientHeight)
      if (anchor) localStorage.setItem(key, serializeReadingPosition(anchor, index, fraction))
    }
    const onScroll = () => {
      clearTimeout(timer)
      timer = setTimeout(save, 200)
    }
    el.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('pagehide', save)
    return () => {
      save()
      el.removeEventListener('scroll', onScroll)
      window.removeEventListener('pagehide', save)
    }
  }, [containerRef, bookId, currentChapter, chapterLoading, chapterText, chapterBlocks, chapterParagraphs])

  // Chapter navigation
  const handlePrevChapter = () => {
    if (currentChapter > 1) setCurrentChapter(currentChapter - 1)
  }
  const handleNextChapter = () => {
    if (currentChapter < totalChapters) setCurrentChapter(currentChapter + 1)
  }

  if (chapterLoading) {
    return (
      <div className={styles.scroll}>
        <article className={styles.content}>
          <div className={styles.chapterSpinner} role="status">
            <div className={styles.spinner} aria-hidden="true" />
            <p>Loading chapter…</p>
          </div>
        </article>
      </div>
    )
  }

  if (!chapterText) {
    return (
      <div className={styles.scroll}>
        <article className={styles.content}>
          <p className={styles.placeholder}>
            Select a chapter from the menu to start reading.
          </p>
        </article>
      </div>
    )
  }

  return (
    <div ref={containerRef} className={styles.scroll}>
      <article className={styles.content}>
        <div className={styles.chapterBody}>
          {chapterTitle && (
            <h1 className={styles.chapterTitle}>{chapterTitle}</h1>
          )}
          
          <div className={styles.chapterText} style={{ height: `${virtualizer.getTotalSize()}px`, position: 'relative' }}>
            {virtualizer.getVirtualItems().map((virtualItem) => {
              const block = blocksToRender[virtualItem.index]

              return (
                <div
                  key={virtualItem.key}
                  data-index={virtualItem.index}
                  ref={virtualizer.measureElement}
                  style={{
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    width: '100%',
                    transform: `translateY(${virtualItem.start}px)`,
                  }}
                >
                  {block.type === 'image' || block.type === 'table' ? (
                    <PdfMediaBlock block={block} onOpenPage={onOpenPage} />
                  ) : (
                    <StructuredTextBlock
                      block={block}
                      highlights={highlights}
                      annotationMap={annotationMap}
                      bookId={bookId}
                      chapterId={currentChapter}
                      onAnnotationSaved={refreshAnnotations}
                    />
                  )}
                  
                  {/* ⏸️ Scene Visualizer paused — inline images disabled.
                  {vis && (
                    <InlineVisual
                      imageUrl={vis.image_url}
                      prompt={vis.prompt}
                      isAuto={vis.is_auto}
                      onLoad={() => virtualizer.measure()}
                    />
                  )}
                  */}

                </div>
              )
            })}
          </div>
        </div>

        {/* Chapter Navigation Buttons */}
        <div className={styles.chapterNav}>
          <button 
            className={styles.navBtn} 
            onClick={handlePrevChapter} 
            disabled={currentChapter <= 1}
          >
            ← Previous Chapter
          </button>
          <button 
            className={styles.navBtn} 
            onClick={handleNextChapter} 
            disabled={currentChapter >= totalChapters}
          >
            Next Chapter →
          </button>
        </div>
      </article>

      {/* Reading progress footer */}
      {totalChapters > 0 && (
        <footer className={styles.progressFooter}>
          <span className={styles.progressChapter}>
            Chapter {currentChapter} of {totalChapters}
          </span>
          <div className={styles.progressBarWrap}>
            <div
              className={styles.progressBarFill}
              style={{ width: `${(currentChapter / totalChapters) * 100}%` }}
            />
          </div>
          <span className={styles.progressTime}>~{minutesLeft} min left</span>
        </footer>
      )}
    </div>
  )
}
