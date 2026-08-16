import apiClient from './client'

export async function saveHighlight({ bookId, chapterId, paraHash, color, text, note }) {
  const { data } = await apiClient.post(`/books/${bookId}/highlights`, {
    book_id: bookId,
    chapter_id: chapterId,
    para_hash: paraHash,
    color,
    selected_text: text,
    note: note || null,
  })
  return data
}

export async function listHighlights(bookId, chapterNum) {
  const params = chapterNum != null ? { chapter: chapterNum } : {}
  const { data } = await apiClient.get(`/books/${bookId}/highlights`, { params })
  return data
}

export async function deleteHighlight(bookId, highlightId) {
  const { data } = await apiClient.delete(`/books/${bookId}/highlights/${highlightId}`)
  return data
}

