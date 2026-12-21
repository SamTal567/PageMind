import client from './client'

/**
 * Generate a visualization image for a selected passage.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {string} params.selectedText - the passage to visualize
 * @param {'scene'|'character'|'mood'|'abstract'} params.mode
 * @param {string} params.paraHash - paragraph identifier
 * @returns {Promise<{image_url, prompt, mode, para_hash}>}
 */
export async function generateVisualization({ bookId, selectedText, mode, paraHash }) {
  const { data } = await client.post('/visualize', {
    book_id: bookId,
    selected_text: selectedText,
    mode,
    para_hash: paraHash,
  }, {timeout:120000})
  return data
}

/**
  * Auto-scan chapter to pick top scene paragraphs and generate FLUX illustrations.
  * @param {number|string} bookId
  * @param {number} chapterNum
  * @returns {Promise<{images: Array}>}
  */
export async function autoVisualizeChapter(bookId, chapterNum) {
  const { data } = await client.post(`/books/${bookId}/chapters/${chapterNum}/auto-visualize`)
  return data?.images ?? []
}

/**
  * Get cached scene visuals for a chapter.
  * @param {number|string} bookId
  * @param {number} chapterNum
  * @returns {Promise<Array>}
  */
export async function getChapterVisuals(bookId, chapterNum) {
  const { data } = await client.get(`/books/${bookId}/chapters/${chapterNum}/visuals`)
  return data?.images ?? []
}

