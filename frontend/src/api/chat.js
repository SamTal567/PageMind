import client from './client'

/**
 * Send a chat message to the AI reading companion.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {string} params.sessionId
 * @param {string} params.message
 * @param {object} [params.context] - optional extra context (current paragraph, etc.)
 * @returns {Promise<{role, content, tool_calls}>}
 */
export async function sendMessage({ bookId, sessionId, message, chapterNum, context, signal }) {
  const { data } = await client.post('/chat', {
    book_id: bookId,
    session_id: sessionId,
    message,
    chapter_num: chapterNum,
    context: context ?? {},
  }, { signal })
  return data
}

/**
 * Get chat history for a session.
 * @param {number|string} bookId
 * @param {string} sessionId
 * @returns {Promise<Array<{role, content, created_at}>>}
 */
export async function getChatHistory(bookId, sessionId) {
  const { data } = await client.get(`/books/${bookId}/chat/${sessionId}`)
  return data
}

/**
 * Delete chat history for a session.
 * @param {number|string} bookId
 * @param {string} sessionId
 */
export async function deleteChatHistory(bookId, sessionId) {
  const { data } = await client.delete(`/books/${bookId}/chat/${sessionId}`)
  return data
}

