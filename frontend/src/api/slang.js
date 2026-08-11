import client from './client'

/**
 * Scan a chapter for slang, idioms, and colloquialisms.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {number|string} params.chapterId
 * @returns {Promise<{phrases: Array<{phrase, literal_meaning, actual_meaning, examples}>}>}
 */
export async function scanSlang({ bookId, chapterId }) {
  const { data } = await client.post('/slang/scan', {
    book_id: Number(bookId),
    chapter_id: Number(chapterId),
  })
  return data
}
