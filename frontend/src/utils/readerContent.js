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

  return `block:${index}`
}

export function findFirstVisibleParagraphIndex(virtualItems, blocks, viewportStart, viewportEnd) {
  const visible = virtualItems
    .filter((item) => item.end > viewportStart && item.start < viewportEnd)
    .sort((left, right) => left.start - right.start)

  return visible.find((item) => blocks[item.index]?.type === 'paragraph')?.index ?? null
}

export function serializeReadingPosition(block, blockIndex) {
  return JSON.stringify({
    version: 2,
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
    return paragraphBlockIndices[Math.min(Number(saved), paragraphBlockIndices.length - 1)]
  }

  try {
    const position = JSON.parse(saved)
    if (position?.version !== 2) return null

    const hashIndex = blocks.findIndex(
      (block) => block.type === 'paragraph' && block.para_hash === position.paraHash,
    )
    if (hashIndex >= 0) return hashIndex

    const paragraphIndex = blocks.findIndex(
      (block) => block.type === 'paragraph'
        && (block.index ?? block.para_index) === position.paraIndex,
    )
    return paragraphIndex >= 0 ? paragraphIndex : null
  } catch {
    return null
  }
}
