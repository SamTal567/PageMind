import client from './client'

/**
 * Generate chapter quiz questions.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {number|string} params.chapterId
 * @returns {Promise<{questions: Array<{question, type, options, answer, explanation}>}>}
 */
export async function generateQuiz({ bookId, chapterId }) {
  const { data } = await client.post('/quiz/generate', {
    book_id: Number(bookId),
    chapter_id: Number(chapterId),
  })
  return data
}

/**
 * Submit quiz attempt results.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {number|string} params.chapterId
 * @param {number} params.score
 * @param {number} params.total
 * @param {Array} params.answers
 * @returns {Promise<{id, ok, score, total}>}
 */
export async function submitQuiz({ bookId, chapterId, score, total, answers }) {
  const { data } = await client.post('/quiz/submit', {
    book_id: Number(bookId),
    chapter_id: Number(chapterId),
    score,
    total,
    answers: answers || [],
  })
  return data
}

/**
 * Get historical quiz attempts and scores for a chapter.
 * @param {number|string} bookId
 * @param {number|string} chapterId
 */
export async function getQuizResults(bookId, chapterId) {
  const { data } = await client.get(`/books/${bookId}/chapters/${chapterId}/quiz-results`)
  return data
}

