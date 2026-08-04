import client from './client'

/**
 * List all chapters for a book.
 * @param {number|string} bookId
 * @returns {Promise<Array<{id, number, title, start_page, word_count}>>}
 */
export async function listChapters(bookId) {
  const { data } = await client.get(`/books/${bookId}/chapters`)
  return data
}

/**
 * Get the full text content of a chapter (used by AI features).
 * @param {number|string} bookId
 * @param {number} chapterNum
 * @returns {Promise<{text_content, word_count}>}
 */
export async function getChapterText(bookId, chapterNum) {
  const { data } = await client.get(`/books/${bookId}/chapters/${chapterNum}/text`)
  return data
}
