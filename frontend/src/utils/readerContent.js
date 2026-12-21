export function getPdfMediaFrameStyle(block) {
  const widthRatio = block.width / block.height

  return {
    aspectRatio: `${block.width} / ${block.height}`,
    width: `min(100%, ${700 * widthRatio}px, ${70 * widthRatio}vh)`,
  }
}

export function getContentBlockKey(block, index) {
  if (block?.type === 'paragraph') {
    return `paragraph:${block.para_hash ?? 'unknown'}:${block.index ?? block.para_index ?? index}`
  }

  if (block?.type === 'image' || block?.type === 'table') {
    return `media:${block.type}:${block.id ?? index}:${block.url}`
  }

  if (block?.type === 'list') {
    const childIdentity = (block.items ?? [])
      .map((item) => `${item.para_hash ?? 'unknown'}:${item.index ?? item.para_index ?? 'unknown'}`)
      .join('|')
    return `list:${childIdentity || index}`
  }

  if (['heading', 'definition', 'quote', 'code', 'scene_break'].includes(block?.type)) {
    return `${block.type}:${block.para_hash ?? 'unknown'}:${block.index ?? block.para_index ?? index}`
  }

  return `block:${index}`
}

export function getReadingAnchors(block) {
  if (block?.type === 'list') return block.items ?? []
  return block?.para_hash ? [block] : []
}

export function readSavedChapter(storage, bookId, totalChapters = Number.POSITIVE_INFINITY) {
  const value = Number(storage?.getItem?.(`pm_chapter_${bookId}`))
  if (!Number.isInteger(value) || value < 1 || value > totalChapters) return 1
  return value
}

export function saveCurrentChapter(storage, bookId, chapter) {
  if (!Number.isInteger(chapter) || chapter < 1) return
  storage?.setItem?.(`pm_chapter_${bookId}`, String(chapter))
}

export function buildNestedListTree(items = []) {
  const roots = []
  const stack = []
  const renderedLevelBySource = new Map()

  items.forEach((item) => {
    const sourceLevel = Number.isInteger(item.level) ? Math.max(0, item.level) : 0
    let level = renderedLevelBySource.get(sourceLevel)
    if (level === undefined) {
      let nearestSourceLevel = -1
      let nearestRenderedLevel = -1
      for (const [knownSourceLevel, knownRenderedLevel] of renderedLevelBySource) {
        if (knownSourceLevel < sourceLevel && knownSourceLevel > nearestSourceLevel) {
          nearestSourceLevel = knownSourceLevel
          nearestRenderedLevel = knownRenderedLevel
        }
      }
      level = nearestRenderedLevel + 1
    }
    level = Math.min(level, stack.length)
    if (level > 0 && !stack[level - 1]?.items.at(-1)) level = 0
    renderedLevelBySource.set(sourceLevel, level)

    stack.length = level + 1
    let list = stack[level]
    if (!list || list.kind !== item.kind) {
      list = { kind: item.kind, items: [] }
      if (level === 0) {
        roots.push(list)
      } else {
        stack[level - 1].items.at(-1).children.push(list)
      }
      stack[level] = list
    }

    list.items.push({ value: item, children: [] })
  })

  return roots
}

export function findFirstVisibleParagraphIndex(virtualItems, blocks, viewportStart, viewportEnd) {
  const visible = virtualItems
    .filter((item) => item.end > viewportStart && item.start < viewportEnd)
    .sort((left, right) => left.start - right.start)

  return visible.find((item) => getReadingAnchors(blocks[item.index]).length > 0)?.index ?? null
}

export function serializeReadingPosition(block, blockIndex, fraction) {
  return JSON.stringify({
    version: 2,
    fraction,
    paraHash: block.para_hash ?? null,
    paraIndex: block.index ?? block.para_index ?? blockIndex,
  })
}

export function resolveReadingPosition(saved, blocks) {
  if (!saved) return null

  if (/^\d+$/.test(saved)) {
    const paragraphBlockIndices = blocks.flatMap((block, blockIndex) => (
      block.type === 'paragraph' ? [blockIndex] : []
    ))
    if (paragraphBlockIndices.length === 0) return null
    return {
      blockIndex: paragraphBlockIndices[Math.min(Number(saved), paragraphBlockIndices.length - 1)],
      childHash: null,
    }
  }

  try {
    const position = JSON.parse(saved)
    if (position?.version !== 2) return null

    const findAnchor = (predicate) => {
      for (let blockIndex = 0; blockIndex < blocks.length; blockIndex += 1) {
        const block = blocks[blockIndex]
        const anchor = getReadingAnchors(block).find(predicate)
        if (anchor) {
          return {
            blockIndex,
            childHash: block.type === 'list' ? anchor.para_hash : null,
          }
        }
      }
      return null
    }

    // Identical paragraphs share a hash. Prefer the exact occurrence, then allow
    // recovery after a reparse has shifted the text or changed the hash.
    const sameHash = anchor => !!position.paraHash && anchor.para_hash === position.paraHash
    const sameIndex = anchor => Number.isInteger(position.paraIndex) &&
      (anchor.index ?? anchor.para_index) === position.paraIndex
    return findAnchor(anchor => sameIndex(anchor) && sameHash(anchor))
      ?? findAnchor(sameHash)
      ?? findAnchor(sameIndex)
  } catch {
    return null
  }
}

export function estimateContentBlockSize(block) {
  if (block?.type === 'image' || block?.type === 'table') {
    const ratio = block.height / block.width
    return Math.min(700, Math.max(160, 720 * ratio)) + 48
  }
  if (block?.type === 'list') return Math.max(96, (block.items?.length ?? 1) * 64)
  if (block?.type === 'code') return 180
  if (block?.type === 'scene_break') return 48
  if (block?.type === 'heading') return 96
  return 150
}


export function pdfPosition(storage, bookId) {
  try {
    const saved = JSON.parse(storage.getItem('pm_pdf_resume_' + bookId))
    if (Number.isSafeInteger(saved?.page) && Number.isSafeInteger(saved.total) &&
        saved.page >= 1 && saved.page <= saved.total) return saved
  } catch {
    // A broken or obsolete position should never prevent opening a book.
  }
  return null
}

export function libraryPosition(storage, book) {
  const pdf = book.format !== 'epub' && pdfPosition(storage, book.id)
  if (pdf) return { label: 'PDF page ' + pdf.page + ' of ' + pdf.total, ratio: pdf.page / pdf.total }
  const chapter = book.progress_chapter || 1
  const count = book.chapters_count
  let fraction = 0
  try {
    const saved = JSON.parse(storage.getItem('pm_scroll_' + book.id + '_' + chapter))
    if (Number.isFinite(saved?.fraction)) fraction = Math.max(0, Math.min(1, saved.fraction))
  } catch {
    // Old clients only saved an anchor.
  }
  return {
    label: 'Chapter ' + chapter + (count ? ' of ' + count : ''),
    ratio: count ? Math.min(1, (chapter - 1 + fraction) / count) : 0,
  }
}
