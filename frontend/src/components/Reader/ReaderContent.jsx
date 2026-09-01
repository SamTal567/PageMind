import React, { useRef, useEffect } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'

import InlineVisual from './InlineVisual'
import PdfMediaBlock from './PdfMediaBlock'
import StructuredTextBlock from './StructuredTextBlock'
import { useReaderStore } from '../../store'
import {
  estimateContentBlockSize,
  findFirstVisibleParagraphIndex,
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
  containerRef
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
    const saved = localStorage.getItem(scrollKey)
    const resolved = resolveReadingPosition(saved, blocksToRender)
    if (resolved === null) return
    let firstFrameId = null
    let secondFrameId = null
    const timeoutId = setTimeout(() => {
      virtualizer.scrollToIndex(resolved.blockIndex, { align: 'start' })
      if (!resolved.childHash) return

      firstFrameId = requestAnimationFrame(() => {
        virtualizer.measure()
        secondFrameId = requestAnimationFrame(() => {
          const el = containerRef.current
          if (!el) return
          const anchor = Array.from(el.querySelectorAll('[data-reading-anchor]'))
            .find((node) => node.dataset.paraHash === resolved.childHash)
          if (!anchor) return

          const offset = anchor.getBoundingClientRect().top - el.getBoundingClientRect().top
          if (Number.isFinite(offset)) el.scrollTop += offset
        })
      })
    }, 50)
    return () => {
      clearTimeout(timeoutId)
      if (firstFrameId !== null) cancelAnimationFrame(firstFrameId)
      if (secondFrameId !== null) cancelAnimationFrame(secondFrameId)
    }
  }, [bookId, currentChapter, chapterLoading, chapterText, chapterBlocks, chapterParagraphs, virtualizer])

  // 2. Save scroll position debounced on scroll event
  useEffect(() => {
    const el = containerRef.current
    if (!el || chapterLoading || !chapterText) return

    let timeoutId = null
    const handleScroll = () => {
      clearTimeout(timeoutId)
      timeoutId = setTimeout(() => {
        const items = virtualizer.getVirtualItems()
        const visibleIndex = findFirstVisibleParagraphIndex(
          items,
          blocksToRender,
          el.scrollTop,
          el.scrollTop + el.clientHeight,
        )
        if (visibleIndex !== null) {
          const block = blocksToRender[visibleIndex]
          let readingAnchor = block

          if (block.type === 'list') {
            const containerBounds = el.getBoundingClientRect()
            const blockElement = Array.from(el.querySelectorAll('[data-index]'))
              .find((node) => node.dataset.index === String(visibleIndex))
            const visibleChild = Array.from(blockElement?.querySelectorAll('[data-reading-anchor]') ?? [])
              .find((node) => {
                const bounds = node.getBoundingClientRect()
                return bounds.bottom > containerBounds.top && bounds.top < containerBounds.bottom
              })
            readingAnchor = block.items.find(
              (item) => item.para_hash === visibleChild?.dataset.paraHash,
            )
          }

          if (!readingAnchor) return
          const scrollKey = `pm_scroll_${bookId}_${currentChapter}`
          localStorage.setItem(
            scrollKey,
            serializeReadingPosition(readingAnchor, visibleIndex),
          )
        }
      }, 300)
    }

    el.addEventListener('scroll', handleScroll, { passive: true })
    return () => {
      clearTimeout(timeoutId)
      el.removeEventListener('scroll', handleScroll)
    }
  }, [containerRef, bookId, currentChapter, chapterLoading, chapterText, chapterBlocks, chapterParagraphs, virtualizer])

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
                    <PdfMediaBlock block={block} />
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
