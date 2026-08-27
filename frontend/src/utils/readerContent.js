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
