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
  })
  return data
}
