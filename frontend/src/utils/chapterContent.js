function isParagraphBlock(block) {
  return block?.type === 'paragraph' && typeof block.text === 'string' && block.text.trim()
}

function isMediaBlock(block) {
  return (block?.type === 'image' || block?.type === 'table')
    && typeof block.url === 'string'
    && block.url.trim()
    && Number.isFinite(block.width)
    && block.width > 0
    && Number.isFinite(block.height)
    && block.height > 0
}

export function normalizeContentBlocks(response, chapterNum) {
  if (Array.isArray(response.content_blocks) && response.content_blocks.length > 0) {
    return response.content_blocks.filter((block) => isParagraphBlock(block) || isMediaBlock(block))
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
