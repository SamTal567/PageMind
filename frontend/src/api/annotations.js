import apiClient from './client'

export async function createAnnotation({ bookId, paraHash, chapterId, noteText, emojis }) {
  const { data } = await apiClient.post(`/books/${bookId}/annotations`, {
    book_id: bookId,
    para_hash: paraHash,
    chapter_id: chapterId,
    note_text: noteText || null,
    emojis: emojis || [],
  })
  return data
}

export async function listAnnotations(bookId) {
  const { data } = await apiClient.get(`/books/${bookId}/annotations`)
  return data
}
