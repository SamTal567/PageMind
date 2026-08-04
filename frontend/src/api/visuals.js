import client from './client'

/**
 * Trigger auto-suggest visualization for a chapter.
 * Returns cached results if available, otherwise generates new ones.
 * @param {number|string} bookId
 * @param {number|string} chapterNum
 * @returns {Promise<{images: Array<{para_index, image_url, prompt}>}>}
 */
export async function suggestVisuals(bookId, chapterNum) {
  const { data } = await client.post(`/books/${bookId}/chapters/${chapterNum}/suggest-visuals`)
  return data
}

/**
 * Get cached visuals for a chapter (fast, no generation).
 * @param {number|string} bookId
 * @param {number|string} chapterNum
 * @returns {Promise<{images: Array<{para_index, image_url, prompt}>}>}
 */
export async function getChapterVisuals(bookId, chapterNum) {
  const { data } = await client.get(`/books/${bookId}/chapters/${chapterNum}/visuals`)
  return data
}
