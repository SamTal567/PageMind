function hasTextIdentity(block) {
  return Number.isInteger(block?.index)
    && typeof block.para_hash === 'string'
    && block.para_hash.trim()
    && typeof block.text === 'string'
    && block.text.trim()
    && (block.source_page == null || (Number.isInteger(block.source_page) && block.source_page > 0))
}

function isParagraphBlock(block) {
  return block?.type === 'paragraph' && hasTextIdentity(block)
}

function isMediaBlock(block) {
  return (block?.type === 'image' || block?.type === 'table')
    && Number.isInteger(block.id)
    && Number.isInteger(block.source_page)
    && block.source_page > 0
    && typeof block.url === 'string'
    && block.url.trim()
    && Number.isFinite(block.width)
    && block.width > 0
    && Number.isFinite(block.height)
    && block.height > 0
    && (block.caption == null || typeof block.caption === 'string')
}

function isListItem(item) {
  return hasTextIdentity(item)
    && (item.kind === 'ordered' || item.kind === 'unordered')
    && typeof item.marker === 'string'
    && item.marker.trim()
    && Number.isInteger(item.level)
    && item.level >= 0
}

function isSemanticBlock(block) {
  if (!hasTextIdentity(block)) return false

  switch (block.type) {
    case 'heading':
      return block.level === 2 || block.level === 3
    case 'definition':
      return block.label == null || typeof block.label === 'string'
    case 'quote':
    case 'code':
    case 'scene_break':
      return true
    default:
      return false
  }
}

function toParagraphFallback(block) {
  if (typeof block?.text !== 'string' || !block.text.trim()) return null

  const paragraph = {
    type: 'paragraph',
    index: block.index,
    para_hash: block.para_hash,
    text: block.text,
  }
  if (block.source_page !== undefined) paragraph.source_page = block.source_page
  return paragraph
}

function normalizeContentBlock(block) {
  if (isParagraphBlock(block) || isMediaBlock(block)) return block
  if (block?.type === 'list') {
    if (Array.isArray(block.items) && block.items.length > 0 && block.items.every(isListItem)) {
      return block
    }
    return toParagraphFallback(block)
  }
  if (isSemanticBlock(block)) return block
  if (block?.type === 'image' || block?.type === 'table') return null
  return toParagraphFallback(block)
}

export function normalizeContentBlocks(response, chapterNum) {
  if (Array.isArray(response.content_blocks) && response.content_blocks.length > 0) {
    return response.content_blocks.map(normalizeContentBlock).filter(Boolean)
  }

  if (Array.isArray(response.paragraphs) && response.paragraphs.length > 0) {
    return response.paragraphs
      .filter((paragraph) => typeof paragraph?.text === 'string' && paragraph.text.trim())
      .map((paragraph) => ({ type: 'paragraph', ...paragraph }))
  }

  if (typeof response.text_content !== 'string') return []

  return response.text_content
    .split(/\n{2,}/)
    .map((paragraph) => paragraph.replace(/\n/g, ' ').replace(/\s{2,}/g, ' ').trim())
    .filter(Boolean)
    .map((text, index) => ({
      type: 'paragraph',
      index,
      para_hash: `fallback_${chapterNum}_${index}`,
      text,
    }))
}
