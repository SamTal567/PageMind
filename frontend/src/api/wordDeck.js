import client from './client'

/**
 * Add a word to the deck with AI-generated definition.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {number|string} params.chapterId
 * @param {string} params.word
 * @param {string} params.sentence - full sentence context from the book
 * @returns {Promise<{id, word, definition, part_of_speech, book_usage, examples}>}
 */
export async function defineWord({ bookId, chapterId, word, sentence }) {
  const { data } = await client.post('/word/define', {
    book_id: bookId,
    chapter_id: chapterId,
    word,
    sentence,
  })
  return data
}

/**
 * Get all word cards for a book.
 * @param {number|string} bookId
 * @returns {Promise<Array>}
 */
export async function getWordDeck(bookId) {
  const { data } = await client.get(`/books/${bookId}/words`)
  return data
}

/**
 * Update FSRS scheduling params for a card.
 * @param {number|string} wordId
 * @param {object} fsrsData
 */
export async function updateWordFsrs(wordId, fsrsData) {
  const { data } = await client.patch(`/words/${wordId}/fsrs`, fsrsData)
  return data
}

/**
 * Delete a word card by ID.
 * @param {number|string} wordId
 */
export async function deleteWordCard(wordId) {
  const { data } = await client.delete(`/words/${wordId}`)
  return data
}


/**
 * Generate a chapter quiz using AI.
 * @param {number|string} bookId
 * @param {number|string} chapterId
 * @returns {Promise<Array<{question, type, options, answer}>>}
 */
export async function generateQuiz(bookId, chapterId) {
  const { data } = await client.post('/quiz/generate', {
    book_id: bookId,
    chapter_id: chapterId,
  })
  return data
}

/**
 * Scan a chapter for slang and idioms.
 * @param {number|string} bookId
 * @param {number|string} chapterId
 * @returns {Promise<Array<{phrase, literal_meaning, actual_meaning, examples}>>}
 */
export async function scanSlang(bookId, chapterId) {
  const { data } = await client.post('/slang/scan', {
    book_id: bookId,
    chapter_id: chapterId,
  })
  return data
}
